"""Run scripts/score_judge.py on a Modal GPU instead of the laptop (baseline 2, D-019).

Run:  modal run scripts/modal_judge.py [--normalize] [--batch 64] [--limit 200]
Needs `pip install -e ".[serve]"`, `modal setup` done once, a Modal secret named `huggingface`
(`modal secret create huggingface HF_TOKEN=<a read-only token>`), and
data/results/dev_candidates.csv (scripts/make_candidates.py). The first call downloads
Qwen3.5-2B into a Modal volume.
Scores go to a persistent volume, so an interrupted or timed-out run resumes where it stopped
(rerun the same command); on success the two CSVs are also written to data/results/ here.
Run the raw variant first: the --normalize run reuses its scores for unchanged queries.
The GPU container exists only while this command runs (D-001); log the hours in the ledger.
"""

import subprocess
import sys
import time
from pathlib import Path

import modal

GPU = "L4"  # 24 GB, bfloat16; enough for a 2B model at batch 64
NAME = "qwen35_2b"

app = modal.App("atlas-judge")
out_vol = modal.Volume.from_name("atlas-judge-out", create_if_missing=True)
hf_cache = modal.Volume.from_name("atlas-hf-cache", create_if_missing=True)
image = (
    # a CUDA "devel" image has nvcc, which causal-conv1d needs to build; torch is pinned to the
    # same CUDA minor version (12.8) so the extension matches
    modal.Image.from_registry("nvidia/cuda:12.8.1-devel-ubuntu22.04", add_python="3.12")
    .pip_install("torch==2.8.0", index_url="https://download.pytorch.org/whl/cu128")
    .pip_install("ninja", "packaging", "wheel", "setuptools")
    .env({"TORCH_CUDA_ARCH_LIST": "8.9", "CAUSAL_CONV1D_FORCE_BUILD": "TRUE", "MAX_JOBS": "4"})
    .run_commands("pip install causal-conv1d --no-build-isolation")  # builds once (L4 = sm_89)
    .pip_install("transformers==5.20.2", "huggingface_hub", "tqdm", "flash-linear-attention")
    .env({"PYTHONPATH": "/root/src", "PYTHONUNBUFFERED": "1"})
    .add_local_dir("src", "/root/src")
    .add_local_dir("scripts", "/root/scripts")
    .add_local_dir("data/pairs", "/root/data/pairs")
    .add_local_file("data/results/dev_candidates.csv", "/root/data/results/dev_candidates.csv")
)


@app.function(
    image=image,
    gpu=GPU,
    volumes={"/out": out_vol, "/root/.cache/huggingface": hf_cache},
    secrets=[modal.Secret.from_name("huggingface")],  # HF_TOKEN: faster, authenticated downloads
    timeout=60 * 60 * 4,
)
def run(normalize: bool, batch: int, limit: int) -> dict[str, str]:
    out = Path("/out")
    (out / "dev_candidates.csv").write_bytes(
        Path("/root/data/results/dev_candidates.csv").read_bytes()
    )
    cmd = [
        sys.executable, "scripts/score_judge.py", "--out-dir", "/out",
        "--pairs-dir", "/root/data/pairs", "--batch", str(batch),
    ]  # fmt: skip
    cmd += ["--normalize"] if normalize else []
    cmd += ["--limit", str(limit)] if limit else []
    proc = subprocess.Popen(cmd, cwd="/root")
    while proc.poll() is None:
        time.sleep(120)
        out_vol.commit()  # keep finished pairs if the container dies
    out_vol.commit()
    if proc.returncode:
        raise SystemExit(f"score_judge.py failed with exit code {proc.returncode}")
    return {p.name: p.read_text() for p in out.glob(f"dev_*{NAME}*.csv")}


@app.local_entrypoint()
def main(normalize: bool = False, batch: int = 64, limit: int = 0, out_dir: str = "data/results"):
    for name, text in run.remote(normalize, batch, limit).items():
        (Path(out_dir) / name).write_text(text)
        print(f"wrote {Path(out_dir) / name}")

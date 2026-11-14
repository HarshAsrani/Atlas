"""Run scripts/score_judge.py on a Modal GPU instead of the laptop (baseline 2, D-019).

Run:  set ATLAS_GPU in .env if needed
Then modal run scripts/modal_judge.py [--tag dev] [--normalize] [--batch 16]
                [--limit 200] [--fresh]
Needs `pip install -e ".[serve]"`, `modal setup` done once, a Modal secret named `huggingface`
(`modal secret create huggingface HF_TOKEN=<a read-only token>`), and
data/results/<tag>_candidates.csv (scripts/make_candidates.py). The first call downloads
Qwen3.5-2B into a Modal volume.
Scores go to a persistent volume, so an interrupted dev run resumes where it stopped
(rerun the same command; --fresh discards the saved pairs and rescores). Test-tag runs are disabled.
On success the two
CSVs are also written to data/results/ here.
Run the raw variant first: the --normalize run reuses its scores for unchanged queries.
The GPU container exists only while this command runs (D-001); log the hours in the ledger.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

import modal
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

GPU = os.environ.get("ATLAS_GPU", "L4")  # e.g. ATLAS_GPU=A100-80GB modal run ...
NAME = "qwen35_2b"

app = modal.App("atlas-judge")
out_vol = modal.Volume.from_name("atlas-judge-out", create_if_missing=True)
hf_cache = modal.Volume.from_name("atlas-hf-cache", create_if_missing=True)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "torch",
        "transformers==5.20.2",
        "huggingface_hub",
        "tqdm",
        "flash-linear-attention",
        "python-dotenv>=1.0",
    )
    .env({"PYTHONPATH": "/root/src", "PYTHONUNBUFFERED": "1"})
    .add_local_dir("src", "/root/src")
    .add_local_dir("scripts", "/root/scripts")
    .add_local_dir("data/pairs", "/root/data/pairs")
)  # causal_conv1d needs a compiler (CUDA devel image); skipped, its fallback costs little
for candidate_file in Path("data/results").glob("*_candidates.csv"):
    image = image.add_local_file(str(candidate_file), f"/root/{candidate_file}")


@app.function(
    image=image,
    gpu=GPU,
    volumes={"/out": out_vol, "/root/.cache/huggingface": hf_cache},
    secrets=[modal.Secret.from_name("huggingface")],  # HF_TOKEN: faster, authenticated downloads
    timeout=60 * 60 * 4,
)
def run(tag: str, normalize: bool, batch: int, limit: int, fresh: bool) -> dict[str, str]:
    if tag == "test":
        raise SystemExit(
            "the original Gate 3 Modal judge pass is frozen; test-tag runs are disabled"
        )
    out = Path("/out")
    (out / f"{tag}_candidates.csv").write_bytes(
        Path(f"/root/data/results/{tag}_candidates.csv").read_bytes()
    )
    cmd = [
        sys.executable, "scripts/score_judge.py", "--out-dir", "/out",
        "--pairs-dir", "/root/data/pairs", "--tag", tag, "--batch", str(batch),
    ]  # fmt: skip
    cmd += ["--normalize"] if normalize else []
    cmd += ["--limit", str(limit)] if limit else []
    cmd += ["--fresh"] if fresh else []
    proc = subprocess.Popen(cmd, cwd="/root")
    while proc.poll() is None:
        time.sleep(120)
        out_vol.commit()  # keep finished pairs if the container dies
    out_vol.commit()
    if proc.returncode:
        raise SystemExit(f"score_judge.py failed with exit code {proc.returncode}")
    return {
        p.name: p.read_text() for p in out.glob(f"{tag}_*{NAME}*") if p.suffix in (".csv", ".json")
    }


@app.function(
    image=image,
    gpu=GPU,
    volumes={"/root/.cache/huggingface": hf_cache},
    secrets=[modal.Secret.from_name("huggingface")],
    timeout=60 * 30,
)
def profile():
    """Where the time goes: `modal run scripts/modal_judge.py::profile` (output in the logs)."""
    subprocess.run([sys.executable, "scripts/profile_judge.py"], cwd="/root", check=True)


@app.function(
    image=image,
    gpu=GPU,
    volumes={"/root/.cache/huggingface": hf_cache},
    secrets=[modal.Secret.from_name("huggingface")],
    timeout=60 * 30,
)
def probe():
    """What the judge answers: `modal run scripts/modal_judge.py::probe` (output in the logs)."""
    subprocess.run([sys.executable, "scripts/probe_judge.py"], cwd="/root", check=True)


@app.local_entrypoint()
def main(
    tag: str = "dev",
    normalize: bool = False,
    batch: int = 16,
    limit: int = 0,
    fresh: bool = False,
    out_dir: str = "data/results",
):
    if tag == "test":
        raise SystemExit(
            "the original Gate 3 Modal judge pass is frozen; use the separately authorized "
            "supplemental challenger workflow"
        )
    for name, text in run.remote(tag, normalize, batch, limit, fresh).items():
        (Path(out_dir) / name).write_text(text)
        print(f"wrote {Path(out_dir) / name}")

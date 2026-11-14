"""Run the one frozen Case B judge-SFT ablation and dev-only evaluation on Modal L4."""

import os
import subprocess
import sys
import time
from pathlib import Path

import modal

RUN_NAME = "caseb_label_only_seed0"
GPU = "L4"
app = modal.App("atlas-judge-sft")
out_vol = modal.Volume.from_name("atlas-judge-sft-out", create_if_missing=True)
hf_cache = modal.Volume.from_name("atlas-hf-cache", create_if_missing=True)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "torch==2.14.1",
        "transformers==5.20.2",
        "peft==0.21.2",
        "huggingface_hub",
        "tqdm",
        "flash-linear-attention",
    )
    .env({"PYTHONPATH": "/root/src", "PYTHONUNBUFFERED": "1"})
    .add_local_dir("src", "/root/src")
    .add_local_dir("scripts", "/root/scripts")
)
for rel in (
    "data/train/triplets_a2.csv",
    "data/train/triplets_a2_manifest.json",
    "data/results/dev_candidates.csv",
    "data/results/dev_scores_qwen35_2b.csv",
    "data/results/dev_scores_f0w25_norm.csv",
    "data/pairs/dev_recall.csv",
    "data/pairs/dev_attacked.csv",
    "data/pairs/dev_panel.csv",
    "data/audit/dev_panel_labels.csv",
):
    image = image.add_local_file(rel, f"/root/{rel}")


@app.function(
    image=image,
    gpu=GPU,
    volumes={"/out": out_vol, "/root/.cache/huggingface": hf_cache},
    secrets=[modal.Secret.from_name("huggingface")],
    timeout=60 * 60 * 3,
)
def run() -> list[str]:
    out = Path("/out")
    out.mkdir(exist_ok=True)
    baseline = out / "dev_scores_qwen35_2b.csv"
    if not baseline.exists():
        baseline.write_bytes(Path("/root/data/results/dev_scores_qwen35_2b.csv").read_bytes())
        (out / "dev_scores_f0w25_norm.csv").write_bytes(
            Path("/root/data/results/dev_scores_f0w25_norm.csv").read_bytes()
        )
        out_vol.commit()
    candidates = out / "dev_candidates.csv"
    if not candidates.exists():
        candidates.write_bytes(Path("/root/data/results/dev_candidates.csv").read_bytes())
        out_vol.commit()

    run_record = out / RUN_NAME / "run.json"
    adapter_config = out / RUN_NAME / "adapter" / "adapter_config.json"
    if run_record.exists() and not adapter_config.exists():
        raise FileNotFoundError(
            f"Completed SFT record exists without its adapter: {adapter_config}"
        )
    commands = []
    if not run_record.exists():
        commands.append(
            [
                sys.executable,
                "scripts/train_judge_sft.py",
                "--triplets",
                "/root/data/train/triplets_a2.csv",
                "--out",
                f"/out/{RUN_NAME}",
            ]
        )
    else:
        print(f"using saved SFT adapter at {adapter_config}; skipping training", flush=True)
    commands += [
        [
            sys.executable,
            "scripts/score_judge.py",
            "--tag",
            "dev",
            "--model",
            "Qwen/Qwen3.5-2B",
            "--adapter",
            f"/out/{RUN_NAME}/adapter",
            "--pairs-dir",
            "/root/data/pairs",
            "--out-dir",
            "/out",
            "--batch",
            "16",
        ],
        [
            sys.executable,
            "scripts/compare_judge_sft.py",
            "--tag",
            "dev",
            "--panel-labels",
            "/root/data/audit/dev_panel_labels.csv",
            "--pairs-dir",
            "/root/data/pairs",
            "--results-dir",
            "/out",
        ],
    ]
    for command in commands:
        print("running:", " ".join(command), flush=True)
        proc = subprocess.Popen(command, cwd="/root", env=os.environ.copy())
        while proc.poll() is None:
            time.sleep(120)
            out_vol.commit()
        out_vol.commit()
        if proc.returncode:
            raise SystemExit(f"command failed with exit code {proc.returncode}: {command[1]}")
    return sorted(str(path.relative_to(out)) for path in out.rglob("*") if path.is_file())


@app.local_entrypoint()
def main(out_dir: str = "data/results", model_dir: str = "models/judge_sft") -> None:
    files = run.remote()
    volume = modal.Volume.from_name("atlas-judge-sft-out")
    for rel in files:
        if rel in {
            "dev_candidates.csv",
            "dev_scores_qwen35_2b.csv",
            "dev_scores_f0w25_norm.csv",
        }:
            continue
        if rel.startswith(f"{RUN_NAME}/adapter/"):
            dest = Path(model_dir) / Path(rel).relative_to(f"{RUN_NAME}/adapter")
        elif rel.startswith(f"{RUN_NAME}/"):
            dest = Path(out_dir) / "judge_sft_runs" / RUN_NAME / Path(rel).relative_to(RUN_NAME)
        else:
            dest = Path(out_dir) / Path(rel).name
        if dest.exists():
            raise FileExistsError(f"Refusing to overwrite local artifact: {dest}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("wb") as f:
            for chunk in volume.read_file(rel):
                f.write(chunk)
        print(f"wrote {dest}")

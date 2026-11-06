"""Run the mmBERT and expanded Qwen dev challenger evaluations in one Modal submission."""

import gzip
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import modal

MMBERT = "jhu-clsp/mmBERT-base"
QWEN = "Qwen/Qwen3.5-2B"
SEEDS = (0, 1, 2)
MMBERT_EPOCHS = 5
QWEN_SEED = 0
QWEN_EPOCHS = 3
QWEN_RUN = "caseb_label_only_3epoch_seed0"
OUT = Path("/out/challengers")
app = modal.App("atlas-model-challengers")
out_vol = modal.Volume.from_name("atlas-model-challengers", create_if_missing=True)
hf_cache = modal.Volume.from_name("atlas-hf-cache", create_if_missing=True)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "torch==2.14.1",
        "transformers==5.20.2",
        "peft==0.21.2",
        "huggingface_hub",
        "tqdm",
        "numpy",
        "rapidfuzz",
        "flash-linear-attention",
    )
    .env({"PYTHONPATH": "/root/src", "PYTHONUNBUFFERED": "1"})
    .add_local_dir("src", "/root/src")
    .add_local_dir("scripts", "/root/scripts")
    .add_local_dir("models/enc_f0", "/root/models/enc_f0")
    .add_local_dir("models/judge_sft", "/root/models/judge_sft")
)
for rel in (
    *(f"data/train/triplets_f{seed}.csv" for seed in SEEDS),
    "data/train/triplets_a2.csv",
    "data/results/dev_candidates.csv",
    "data/pairs/dev_recall.csv",
    "data/pairs/dev_attacked.csv",
    "data/pairs/dev_panel.csv",
    "/tmp/atlas_sdn_enhanced.xml.gz",
):
    if rel.startswith("/"):
        image = image.add_local_file(rel, "/root/data/raw/treasury/sdn_enhanced.xml.gz")
    else:
        image = image.add_local_file(rel, f"/root/{rel}")


@app.function(
    image=image,
    gpu="L4",
    volumes={"/out": out_vol, "/root/.cache/huggingface": hf_cache},
    secrets=[modal.Secret.from_name("huggingface")],
    timeout=60 * 60 * 10,
)
def run() -> list[str]:
    OUT.mkdir(parents=True, exist_ok=True)
    existing = [path for path in OUT.rglob("*") if path.is_file()]
    if existing:
        raise FileExistsError(
            f"Refusing to reuse non-empty Modal output volume {OUT}; archive it before a new run"
        )
    xml_path = Path("/root/data/raw/treasury/sdn_enhanced.xml")
    xml_path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(str(xml_path) + ".gz", "rb") as source, xml_path.open("wb") as target:
        shutil.copyfileobj(source, target)

    def execute(command: list[str]) -> None:
        print("running:", " ".join(command), flush=True)
        proc = subprocess.Popen(command, cwd="/root")
        while proc.poll() is None:
            time.sleep(120)
            out_vol.commit()
        out_vol.commit()
        if proc.returncode:
            raise SystemExit(f"command failed ({proc.returncode}): {command[1]}")

    def score_encoder(name: str, model_path: str, results: Path, xml: Path) -> None:
        execute(
            [
                sys.executable,
                "/root/scripts/score_systems.py",
                "--tag",
                "dev",
                "--systems",
                "",
                "--encoder",
                model_path,
                "--encoder-name",
                name,
                "--out-dir",
                str(results),
                "--xml",
                str(xml),
                "--device",
                "cuda",
            ]
        )

    def score_judge(label: str, candidates: Path, adapter: str | None = None) -> Path:
        score_dir = OUT / "qwen" / label
        score_dir.mkdir(parents=True, exist_ok=True)
        candidate_file = score_dir / "dev_candidates.csv"
        if not candidate_file.exists():
            candidate_file.write_bytes(candidates.read_bytes())
            out_vol.commit()
        command = [
            sys.executable,
            "/root/scripts/score_judge.py",
            "--tag",
            "dev",
            "--model",
            QWEN,
            "--pairs-dir",
            "/root/data/pairs",
            "--out-dir",
            str(score_dir),
            "--batch",
            "16",
        ]
        if adapter:
            command += ["--adapter", adapter]
        execute(command)
        return score_dir

    # mmBERT: pretrained baseline plus five-epoch fine-tuning on all three D-028 A2 triplet seeds.
    mm_root = OUT / "mmbert"
    mm_results = mm_root / "results"
    mm_results.mkdir(parents=True, exist_ok=True)
    score_encoder("mmbert_base_pretrained", MMBERT, mm_results, xml_path)
    for seed in SEEDS:
        name = f"mmbert_base_f{seed}"
        model_dir = mm_root / "models" / name
        execute(
            [
                sys.executable,
                "/root/scripts/train_encoder.py",
                "--triplets",
                f"/root/data/train/triplets_f{seed}.csv",
                "--base",
                MMBERT,
                "--out",
                str(model_dir),
                "--epochs",
                str(MMBERT_EPOCHS),
                "--batch",
                "32",
                "--lr",
                "2e-5",
                "--max-len",
                "48",
                "--seed",
                str(seed),
                "--half",
            ]
        )
        train_log = json.loads((model_dir / "train_log.json").read_text())
        if (
            train_log["base"] != MMBERT
            or train_log["seed"] != seed
            or train_log["epochs"] != MMBERT_EPOCHS
        ):
            raise RuntimeError(f"Unexpected mmBERT training record: {model_dir / 'train_log.json'}")
        score_encoder(name, str(model_dir), mm_results, xml_path)
        execute(
            [
                sys.executable,
                "/root/scripts/score_fusion.py",
                "--tag",
                "dev",
                "--encoder",
                str(model_dir),
                "--weights",
                "0,0.25",
                "--name",
                name,
                "--check-against",
                f"{name}_norm",
                "--out-dir",
                str(mm_results),
                "--xml",
                str(xml_path),
                "--device",
                "cuda",
            ]
        )

    # Qwen: create the D-028 seed-0 top-5 list and train a matched three-epoch seed-0 adapter.
    qwen_root = OUT / "qwen"
    d028_candidates = qwen_root / "d028_candidates" / "dev_candidates.csv"
    d028_candidates.parent.mkdir(parents=True, exist_ok=True)
    if not d028_candidates.exists():
        execute(
            [
                sys.executable,
                "/root/scripts/make_candidates.py",
                "--tag",
                "dev",
                "--encoder",
                "/root/models/enc_f0",
                "--k",
                "5",
                "--pairs-dir",
                "/root/data/pairs",
                "--out-dir",
                str(d028_candidates.parent),
                "--xml",
                str(xml_path),
                "--device",
                "cuda",
            ]
        )

    run_dir = qwen_root / "runs" / QWEN_RUN
    run_record = run_dir / "run.json"
    adapter = run_dir / "adapter"
    if run_record.exists() and not (adapter / "adapter_config.json").exists():
        raise FileNotFoundError(f"SFT run record exists without adapter: {adapter}")
    if not run_record.exists():
        execute(
            [
                sys.executable,
                "/root/scripts/train_judge_sft.py",
                "--triplets",
                "/root/data/train/triplets_a2.csv",
                "--out",
                str(run_dir),
                "--seed",
                str(QWEN_SEED),
                "--epochs",
                str(QWEN_EPOCHS),
            ]
        )

    score_judge("d028_base", d028_candidates)
    score_judge("d028_sft_1epoch", d028_candidates, "/root/models/judge_sft")
    score_judge("d028_sft_3epoch", d028_candidates, str(adapter))
    score_judge(
        "encoder_v1_sft_3epoch",
        Path("/root/data/results/dev_candidates.csv"),
        str(adapter),
    )

    expected_mmbert = [
        mm_results / f"dev_scores_mmbert_base_pretrained{suffix}.csv" for suffix in ("", "_norm")
    ]
    for seed in SEEDS:
        name = f"mmbert_base_f{seed}"
        expected_mmbert.extend(
            mm_results / f"dev_scores_{name}{suffix}.csv" for suffix in ("", "_norm")
        )
        expected_mmbert.extend(
            mm_results / f"dev_scores_{name}w{weight:02d}_norm.csv" for weight in (0, 25)
        )
    missing = [str(path) for path in expected_mmbert if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"mmBERT score files are missing: {missing}")

    return sorted(str(path.relative_to(OUT)) for path in OUT.rglob("*") if path.is_file())


@app.local_entrypoint()
def main(call_id: str | None = None) -> None:
    mm_results = Path("data/results/mmbert_challenger")
    qwen_results = Path("data/results/qwen_sft_3epoch")
    qwen_one = Path("data/results/qwen_d028_1epoch")
    qwen_three = Path("data/results/qwen_d028_3epoch")
    qwen_model = Path("models/judge_sft_3epoch_seed0")
    run_manifest = Path("data/results/model_challengers_dev_manifest.json")
    call_path = Path("data/results/model_challengers.call.json")
    expected_existing = [
        mm_results,
        *(Path("models") / f"mmbert_base_f{seed}" for seed in SEEDS),
        qwen_results,
        qwen_one,
        qwen_three,
        qwen_model,
        Path("data/results/judge_sft_runs") / QWEN_RUN,
        run_manifest,
    ]
    if call_id is None:
        existing = [str(path) for path in expected_existing if path.exists()]
        if existing:
            raise FileExistsError(f"Refusing to overwrite existing challenger outputs: {existing}")
        if call_path.exists():
            raise FileExistsError(
                f"Refusing to overwrite {call_path}; pass its function call ID to resume"
            )
    else:
        if not call_path.exists():
            raise FileNotFoundError(f"Cannot resume {call_id}: {call_path} is missing")
        recorded_call_id = json.loads(call_path.read_text()).get("function_call_id")
        if recorded_call_id != call_id:
            raise ValueError(f"Resume ID {call_id} does not match {call_path}: {recorded_call_id}")

    active_call_id = call_id
    if call_id:
        call = modal.FunctionCall.from_id(call_id)
    else:
        call = run.spawn()
        active_call_id = call.object_id
        call_path.parent.mkdir(parents=True, exist_ok=True)
        call_path.write_text(
            json.dumps({"function_call_id": active_call_id, "scope": "dev only"}, indent=2) + "\n"
        )
        print(f"Modal function call: {active_call_id}", flush=True)

    while True:
        try:
            files = call.get(timeout=30)
            break
        except TimeoutError:
            print("mmBERT and Qwen dev challenger job is still running on Modal", flush=True)

    volume = modal.Volume.from_name("atlas-model-challengers")
    for rel in files:
        parts = Path(rel).parts
        if parts[0] == "mmbert" and parts[1] == "models":
            destination = Path("models") / Path(*parts[2:])
        elif parts[0] == "mmbert" and parts[1] == "results":
            destination = mm_results / Path(*parts[2:])
        elif parts[:2] == ("qwen", "runs"):
            run_parts = parts[2:]
            if run_parts[0] == QWEN_RUN and run_parts[1] == "adapter":
                destination = qwen_model / Path(*run_parts[2:])
            else:
                destination = Path("data/results/judge_sft_runs") / Path(*run_parts)
        elif parts[:2] == ("qwen", "d028_candidates"):
            destination = qwen_one / "dev_candidates.csv"
        elif parts[:2] == ("qwen", "d028_base"):
            if parts[2] == "dev_candidates.csv":
                continue
            destination = qwen_one / Path(*parts[2:])
        elif parts[:2] == ("qwen", "d028_sft_1epoch"):
            if parts[2] == "dev_candidates.csv":
                continue
            destination = qwen_one / Path(*parts[2:])
        elif parts[:2] == ("qwen", "d028_sft_3epoch"):
            if parts[2] == "dev_candidates.csv":
                continue
            destination = qwen_three / Path(*parts[2:])
        elif parts[:2] == ("qwen", "encoder_v1_sft_3epoch"):
            if parts[2] == "dev_candidates.csv":
                continue
            destination = qwen_results / "encoder_v1" / Path(*parts[2:])
        else:
            raise ValueError(f"Unexpected Modal output path: {rel}")

        if destination.exists() and call_id is None:
            raise FileExistsError(f"Refusing to overwrite local artifact: {destination}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".download")
        with temporary.open("wb") as output:
            for chunk in volume.read_file(f"challengers/{rel}"):
                output.write(chunk)
        temporary.replace(destination)
        print(f"wrote {destination}", flush=True)

    original_qwen_run = json.loads(
        Path("data/results/judge_sft_runs/caseb_label_only_seed0/run.json").read_text()
    )
    three_epoch_qwen_run = json.loads(
        Path("data/results/judge_sft_runs").joinpath(QWEN_RUN, "run.json").read_text()
    )
    if (
        three_epoch_qwen_run["seed"] != QWEN_SEED
        or three_epoch_qwen_run["epochs"] != QWEN_EPOCHS
        or three_epoch_qwen_run["train_triplets_sha256"]
        != original_qwen_run["train_triplets_sha256"]
        or three_epoch_qwen_run["sampled_entities"] != original_qwen_run["sampled_entities"]
    ):
        raise RuntimeError(
            "The three-epoch Qwen run did not reuse the frozen seed-0 training sample"
        )
    subprocess.run(
        [
            sys.executable,
            "scripts/report_model_challengers.py",
            "--function-call-id",
            active_call_id,
        ],
        check=True,
    )
    call_path.unlink(missing_ok=True)
    print(f"wrote {run_manifest}")

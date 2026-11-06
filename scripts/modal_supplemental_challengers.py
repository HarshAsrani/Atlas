"""Run one frozen supplemental test pass as parallel Modal GPU tasks."""

import gzip
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import modal

OUT = Path("/out/supplemental")
LOCAL = Path("data/results/supplemental_challengers")
FREEZE = LOCAL / "freeze.json"
CALL = LOCAL / "modal_call.json"
APP = modal.App("atlas-supplemental-challengers")
VOLUME = modal.Volume.from_name(
    "atlas-supplemental-challengers-v2", create_if_missing=True, version=2
)
CACHE = modal.Volume.from_name("atlas-hf-cache", create_if_missing=True)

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
    .add_local_dir("models/judge_sft_3epoch_seed0", "/root/models/judge_sft_3epoch_seed0")
    .add_local_dir("models/mmbert_base_f0", "/root/models/mmbert_base_f0")
    .add_local_dir("models/mmbert_base_f1", "/root/models/mmbert_base_f1")
    .add_local_dir("models/mmbert_base_f2", "/root/models/mmbert_base_f2")
    .add_local_file(str(FREEZE), "/root/data/results/supplemental_challengers/freeze.json")
    .add_local_file(
        "data/results/qwen_base_reference.json", "/root/data/results/qwen_base_reference.json"
    )
    .add_local_file("/tmp/atlas_sdn_enhanced.xml.gz", "/root/data/raw/treasury/sdn_enhanced.xml.gz")
)
for part in ("recall", "attacked", "panel"):
    image = image.add_local_file(f"data/pairs/test_{part}.csv", f"/root/data/pairs/test_{part}.csv")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def frozen_inputs() -> tuple[Path, dict]:
    xml = Path("/root/data/raw/treasury/sdn_enhanced.xml")
    if not xml.exists():
        with gzip.open(str(xml) + ".gz", "rb") as source, xml.open("wb") as target:
            shutil.copyfileobj(source, target)
    frozen = json.loads(Path("/root/data/results/supplemental_challengers/freeze.json").read_text())
    for rel, expected in frozen["sha256"].items():
        path = Path("/root") / rel
        if (
            rel.startswith(("models/", "src/", "scripts/", "data/pairs/test_"))
            and not path.exists()
        ):
            raise RuntimeError(f"Frozen scoring input missing on Modal: {rel}")
        if path.exists() and sha256(path) != expected:
            raise RuntimeError(f"Frozen input changed on Modal: {rel}")
    return xml, frozen


def execute(command: list[str]) -> None:
    print("running:", " ".join(command), flush=True)
    subprocess.run(command, cwd="/root", check=True)
    VOLUME.commit()


@APP.function(
    image=image,
    gpu="L4",
    volumes={"/out": VOLUME, "/root/.cache/huggingface": CACHE},
    secrets=[modal.Secret.from_name("huggingface")],
    timeout=60 * 60 * 4,
)
def prepare_candidates() -> str:
    xml, frozen = frozen_inputs()
    dest = OUT / "qwen_candidates"
    dest.mkdir(parents=True, exist_ok=True)
    path = dest / "test_candidates.csv"
    if not path.exists():
        scratch = Path("/tmp/atlas_test_candidates")
        scratch.mkdir()
        execute(
            [
                sys.executable,
                "/root/scripts/make_candidates.py",
                "--tag",
                "test",
                "--encoder",
                "/root/models/enc_f0",
                "--k",
                "5",
                "--out-dir",
                str(scratch),
                "--xml",
                str(xml),
                "--device",
                "cuda",
            ]
        )
        temporary = dest / "test_candidates.csv.tmp"
        shutil.copyfile(scratch / "test_candidates.csv", temporary)
        temporary.replace(path)
        VOLUME.commit()
    from huggingface_hub import snapshot_download

    snapshot_download("Qwen/Qwen3.5-2B", revision=frozen["qwen_revision"])
    CACHE.commit()
    digest = sha256(path)
    print(f"D-028 top-five shortlist frozen: {digest}; Qwen {frozen['qwen_revision']}", flush=True)
    return digest


@APP.function(
    image=image,
    gpu="L4",
    volumes={"/out": VOLUME, "/root/.cache/huggingface": CACHE},
    secrets=[modal.Secret.from_name("huggingface")],
    timeout=60 * 60 * 4,
)
def score_mmbert(seed: int) -> list[str]:
    if seed not in (0, 1, 2):
        raise ValueError(seed)
    xml, frozen = frozen_inputs()
    name = f"mmbert_base_f{seed}"
    system = f"{name}w25_norm"
    if system not in frozen["mmbert_systems"]:
        raise ValueError(f"System is outside freeze: {system}")
    dest = OUT / "mmbert"
    dest.mkdir(parents=True, exist_ok=True)
    score = dest / f"test_scores_{system}.csv"
    match = dest / f"test_matches_{system}.csv"
    if score.exists() and match.exists():
        return [str(score.relative_to(OUT)), str(match.relative_to(OUT))]
    if score.exists() or match.exists():
        raise FileExistsError(f"Partial mmBERT output for {system}")
    execute(
        [
            sys.executable,
            "/root/scripts/score_fusion.py",
            "--tag",
            "test",
            "--encoder",
            f"/root/models/{name}",
            "--weights",
            "0.25",
            "--matches",
            "--name",
            name,
            "--out-dir",
            str(dest),
            "--xml",
            str(xml),
            "--device",
            "cuda",
        ]
    )
    return [str(score.relative_to(OUT)), str(match.relative_to(OUT))]


@APP.function(
    image=image,
    gpu="L4",
    volumes={"/out": VOLUME, "/root/.cache/huggingface": CACHE},
    secrets=[modal.Secret.from_name("huggingface")],
    timeout=60 * 60 * 4,
)
def score_qwen(epoch: int, candidates_sha256: str) -> list[str]:
    if epoch not in (1, 3):
        raise ValueError(epoch)
    _, frozen = frozen_inputs()
    VOLUME.reload()
    CACHE.reload()
    source = OUT / "qwen_candidates/test_candidates.csv"
    if sha256(source) != candidates_sha256:
        raise ValueError("Qwen shortlist differs from the shared frozen candidates")
    pin = json.loads(Path("/root/data/results/qwen_base_reference.json").read_text())
    if pin["revision"] != frozen["qwen_revision"]:
        raise ValueError("Qwen base revision differs from freeze")
    adapter = "judge_sft" if epoch == 1 else "judge_sft_3epoch_seed0"
    dest = OUT / f"qwen_{epoch}epoch"
    dest.mkdir(parents=True, exist_ok=True)
    candidate_copy = dest / "test_candidates.csv"
    if candidate_copy.exists():
        if sha256(candidate_copy) != candidates_sha256:
            raise ValueError("Copied shortlist changed")
    else:
        shutil.copyfile(source, candidate_copy)
        VOLUME.commit()
    score = dest / "test_scores_qwen35_2b_sft.csv"
    if not score.exists():
        execute(
            [
                sys.executable,
                "/root/scripts/score_judge.py",
                "--tag",
                "test",
                "--model",
                pin["model_id"],
                "--revision",
                pin["revision"],
                "--adapter",
                f"/root/models/{adapter}",
                "--out-dir",
                str(dest),
                "--batch",
                "16",
                "--device",
                "cuda",
            ]
        )
    return sorted(str(p.relative_to(OUT)) for p in dest.glob("*") if p.is_file())


@APP.function(
    image=modal.Image.debian_slim(python_version="3.12"),
    volumes={"/out": VOLUME},
    timeout=60 * 60 * 4,
)
def orchestrate() -> list[str]:
    OUT.mkdir(parents=True, exist_ok=True)
    if any(p.is_file() for p in OUT.rglob("*")):
        raise FileExistsError(f"Refusing to reuse nonempty supplemental volume: {OUT}")
    candidate_call = prepare_candidates.spawn()
    mm_calls = [score_mmbert.spawn(seed) for seed in range(3)]
    candidate_digest = candidate_call.get()
    qwen_calls = [score_qwen.spawn(epoch, candidate_digest) for epoch in (1, 3)]
    for call in [*mm_calls, *qwen_calls]:
        call.get()
    VOLUME.reload()
    expected = [
        OUT / "qwen_candidates/test_candidates.csv",
        *(OUT / f"mmbert/test_scores_mmbert_base_f{s}w25_norm.csv" for s in range(3)),
        *(OUT / f"mmbert/test_matches_mmbert_base_f{s}w25_norm.csv" for s in range(3)),
        *(OUT / f"qwen_{e}epoch/test_scores_qwen35_2b_sft.csv" for e in (1, 3)),
    ]
    if not all(p.is_file() for p in expected):
        raise RuntimeError("Supplemental score files are incomplete")
    return sorted(str(p.relative_to(OUT)) for p in OUT.rglob("*") if p.is_file())


@APP.local_entrypoint()
def main(call_id: str | None = None) -> None:
    subprocess.run([sys.executable, "scripts/supplemental_freeze.py", "--check"], check=True)
    if call_id:
        if not CALL.exists() or json.loads(CALL.read_text()).get("function_call_id") != call_id:
            raise ValueError(f"Resume ID does not match {CALL}")
        call = modal.FunctionCall.from_id(call_id)
    else:
        if CALL.exists() or (LOCAL / "scores").exists():
            raise FileExistsError("Supplemental pass already started locally")
        call = orchestrate.spawn()
        CALL.write_text(json.dumps({"function_call_id": call.object_id}, indent=2) + "\n")
        print(f"Modal function call: {call.object_id}", flush=True)
    while True:
        try:
            files = call.get(timeout=30)
            break
        except TimeoutError:
            print("Parallel supplemental test scoring still running on Modal", flush=True)
    destination = LOCAL / "scores"
    destination.mkdir(exist_ok=True)
    volume = modal.Volume.from_name("atlas-supplemental-challengers-v2", version=2)
    for rel in files:
        target = destination / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            continue  # an earlier download from this completed call
        temporary = target.with_name(target.name + ".download")
        with temporary.open("wb") as output:
            for chunk in volume.read_file(f"supplemental/{rel}"):
                output.write(chunk)
        temporary.replace(target)
        print(f"wrote {target}", flush=True)

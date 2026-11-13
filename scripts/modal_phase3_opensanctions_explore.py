"""One approved L4 call for the fixed 2,000-pair, label-free exploratory comparison.

Run only after the pre-score manifest exists and this exact upload is approved:
    modal run scripts/modal_phase3_opensanctions_explore.py
No upstream labels, review rows, sealed holdout, OFAC XML, or old test files are uploaded.
"""

import csv
import io
import json
import os
import tempfile
import time
from pathlib import Path

import modal
from scripts.phase3_opensanctions_explore_freeze import (
    IMAGE_PACKAGES,
    METHODS,
    MODELS,
    ROOT,
    verify,
)
from scripts.phase3_opensanctions_explore_freeze import (
    OUT as FREEZE,
)
from scripts.phase3_opensanctions_pair_scores import sha256

OUT = ROOT / "data/private/opensanctions_exploratory_scores"
RECEIPT = ROOT / "data/results/phase3_opensanctions_exploratory_run_receipt.json"
UPLOAD = (
    "data/private/opensanctions_pairs_exploratory_inputs.csv",
    "data/results/phase3_opensanctions_exploratory_inputs_manifest.json",
    "data/results/qwen_base_reference.json",
    "data/results/phase3_opensanctions_exploratory_run_manifest.json",
    "scripts/phase3_opensanctions_explore_freeze.py",
    "scripts/phase3_opensanctions_pair_scores.py",
    "src/atlas/__init__.py",
    "src/atlas/encoder.py",
    "src/atlas/judge.py",
    "src/atlas/seeds.py",
)
APP = modal.App("atlas-phase3-opensanctions-explore")
CACHE = modal.Volume.from_name("atlas-hf-cache", create_if_missing=True)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(*IMAGE_PACKAGES)
    .env({"PYTHONPATH": "/root/src:/root", "PYTHONUNBUFFERED": "1"})
)
for relative in UPLOAD:
    image = image.add_local_file(str(ROOT / relative), f"/root/{relative}")
for name in MODELS:
    image = image.add_local_dir(str(ROOT / "models" / name), f"/root/models/{name}")


@APP.function(
    image=image,
    gpu="L4",
    cpu=2,
    memory=16384,
    volumes={"/root/.cache/huggingface": CACHE},
    secrets=[modal.Secret.from_name("huggingface")],
    timeout=60 * 60 * 2,
)
def run(expected_freeze_sha256: str) -> dict:
    import gc
    import importlib.metadata
    import platform

    import torch
    import transformers
    from scripts.phase3_opensanctions_pair_scores import read_pairs, scores

    root = Path("/root")
    freeze_path = root / "data/results/phase3_opensanctions_exploratory_run_manifest.json"
    freeze = json.loads(freeze_path.read_text())
    if sha256(freeze_path) != expected_freeze_sha256 or tuple(freeze["methods"]) != METHODS:
        raise ValueError("Uploaded method lock differs from local lock")
    for relative in UPLOAD:
        if relative.endswith("run_manifest.json"):
            continue
        if (
            relative in freeze["file_sha256"]
            and sha256(root / relative) != freeze["file_sha256"][relative]
        ):
            raise ValueError(f"Uploaded file differs from lock: {relative}")
    for relative, digest in freeze["file_sha256"].items():
        if relative.startswith("models/") and sha256(root / relative) != digest:
            raise ValueError(f"Uploaded checkpoint differs from lock: {relative}")
    pairs = read_pairs(root / UPLOAD[0])
    results = {}
    seconds = {}
    for method in METHODS:
        start = time.perf_counter()
        values = scores(method, pairs, root / "models", "cuda")
        output = io.StringIO(newline="")
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(("pair_id", "score"))
        writer.writerows(
            (row["pair_id"], repr(float(value))) for row, value in zip(pairs, values, strict=True)
        )
        results[method] = output.getvalue()
        seconds[method] = time.perf_counter() - start
        print(f"{method}: {len(values)} pairs in {seconds[method]:.1f}s", flush=True)
        gc.collect()
        torch.cuda.empty_cache()
    return {
        "scores": results,
        "seconds": seconds,
        "runtime": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            **{
                name: importlib.metadata.version(name)
                for name in ("peft", "rapidfuzz", "flash-linear-attention")
            },
        },
    }


@APP.local_entrypoint()
def main() -> None:
    if OUT.exists() or RECEIPT.exists():
        raise FileExistsError("Refusing to overwrite exploratory scores or receipt")
    freeze = json.loads(FREEZE.read_text())
    verify(freeze)
    result = run.remote(sha256(FREEZE))
    if set(result["scores"]) != set(METHODS):
        raise ValueError("Remote scorer returned incomplete methods")
    from scripts.phase3_opensanctions_explore_report import read_scores
    from scripts.phase3_opensanctions_pair_scores import read_pairs

    ids = [row["pair_id"] for row in read_pairs(ROOT / UPLOAD[0])]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="atlas-explore-", dir=OUT.parent) as temp:
        temporary = Path(temp) / "scores"
        temporary.mkdir()
        for method in METHODS:
            path = temporary / f"{method}.csv"
            path.write_text(result["scores"][method])
            read_scores(path, ids)
        if OUT.exists():
            raise FileExistsError(f"Refusing to overwrite {OUT}")
        os.rename(temporary, OUT)
    RECEIPT.write_text(
        json.dumps(
            {
                "status": "label_free_exploratory_scores_complete",
                "freeze_sha256": sha256(FREEZE),
                "pair_count": len(ids),
                "score_sha256": {method: sha256(OUT / f"{method}.csv") for method in METHODS},
                "seconds": result["seconds"],
                "runtime": result["runtime"],
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    print(f"Saved {len(METHODS)} label-free score files and a run receipt")

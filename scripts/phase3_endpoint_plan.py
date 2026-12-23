"""Freeze the Week 10 endpoint and fixed dev load before deployment."""

import csv
import hashlib
import json
from pathlib import Path

from scripts.phase3_endpoint_core import PATHS
from scripts.phase3_transformers_repeat_plan import PACKAGES as ACCELERATED_PACKAGES

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data/results"
OUT = RESULTS / "phase3_endpoint_plan.json"
MODEL_DIRS = ("enc_f0", "mmbert_base_f0", "judge_sft", "judge_sft_3epoch_seed0")
DEPLOY_FILES = (
    "data/raw/treasury/sdn_enhanced.xml",
    "data/results/qwen_base_reference.json",
    "data/results/dev_phase3_router_trace_manifest.json",
    "scripts/phase3_endpoint_core.py",
    "scripts/phase3_endpoint_plan.py",
    "scripts/phase3_transformers_repeat_plan.py",
    "scripts/phase3_live_inference.py",
    "scripts/phase3_router_policy.py",
    "scripts/modal_phase3_endpoint.py",
)
LOAD_FILES = (
    "data/results/phase3_live_latency.json",
    "data/pairs/dev_recall.csv",
    "data/pairs/dev_attacked.csv",
    "data/pairs/dev_panel.csv",
    "data/audit/dev_panel_labels.csv",
    "scripts/phase3_endpoint_load.py",
    "data/results/dev_phase3_router_trace.csv",
    "data/results/dev_scores_f0w25_norm.csv",
    "scripts/phase3_endpoint_demo.py",
)
PACKAGES = (*ACCELERATED_PACKAGES, "numpy==2.5.4", "rapidfuzz==3.14.6")
GATEWAY_PACKAGES = ("fastapi[standard]==0.162.5",)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def deployment_paths(root: Path = ROOT) -> list[str]:
    paths = [*DEPLOY_FILES]
    paths.extend(str(path.relative_to(root)) for path in (root / "src/atlas").rglob("*.py"))
    for model in MODEL_DIRS:
        paths.extend(
            str(path.relative_to(root))
            for path in (root / "models" / model).iterdir()
            if path.is_file()
        )
    return sorted(paths)


def verify_files(root: Path, hashes: dict[str, str]) -> None:
    for relative, expected in hashes.items():
        path = root / relative
        if not path.is_file() or sha256(path) != expected:
            raise ValueError(f"Locked endpoint input changed: {relative}")


def make_plan(root: Path = ROOT) -> dict:
    previous = json.loads((root / LOAD_FILES[0]).read_text())
    ids = previous["query_ids"]
    if len(ids) != 300 or len(ids) != len(set(ids)):
        raise ValueError("The fixed 300-ID dev workload changed")
    for relative in LOAD_FILES[1:5]:
        if sha256(root / relative) != previous["input_sha256"][relative]:
            raise ValueError(f"The fixed dev workload changed: {relative}")
    trace = json.loads((root / DEPLOY_FILES[2]).read_text())
    if sha256(root / LOAD_FILES[6]) != trace["trace_sha256"]:
        raise ValueError("The saved D-038 dev trace changed")
    d028 = next(system for system in previous["systems"] if system["system"] == "d028_full_list")
    if sha256(root / LOAD_FILES[7]) != d028["saved_dev_score_drift"]["reference_sha256"]:
        raise ValueError("The saved D-028 dev scores changed")
    policy = trace["policy"]
    if policy["retriever"] != "d028_f0w25_norm" or policy["judge"] != "qwen_3epoch":
        raise ValueError("The saved D-038 policy changed")
    with (root / LOAD_FILES[6]).open(newline="") as source:
        trace_rows = {row["id"]: row for row in csv.DictReader(source)}
    routed = [query_id for query_id in ids if trace_rows[query_id]["judge_requested"] == "True"]
    if not routed:
        raise ValueError("The fixed dev workload has no in-band warmup query")
    warmup_id = min(
        routed,
        key=lambda query_id: (
            abs(float(trace_rows[query_id]["encoder_score"]) - policy["encoder_threshold"]),
            query_id,
        ),
    )
    paths = deployment_paths(root)
    return {
        "scope": "D-028 active endpoint and four isolated comparison/shadow paths; dev load only",
        "paths": PATHS,
        "policy": {key: policy[key] for key in ("encoder_threshold", "radius", "judge_threshold")},
        "query_ids": ids,
        "warmup_query_id": warmup_id,
        "load_levels": ("serial", 1, 4, 8, 16),
        "cold_starts": 3,
        "timeout_seconds": 145,
        "max_pass_seconds": 900,
        "max_load_seconds": 7200,
        "retries": 0,
        "active_preflight": {"maximum_decision_flips": 0, "maximum_score_delta": 1e-5},
        "gpu": "L4",
        "gpu_max_containers_per_path": 2,
        "gpu_max_concurrent_inputs_per_container": 1,
        "gpu_memory_stop_mib": 22528,
        "scaledown_window_seconds": 120,
        "packages": PACKAGES,
        "gateway_packages": GATEWAY_PACKAGES,
        "deployment_sha256": {relative: sha256(root / relative) for relative in paths},
        "load_sha256": {relative: sha256(root / relative) for relative in LOAD_FILES},
    }


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUT}")
    OUT.write_text(json.dumps(make_plan(), indent=2, sort_keys=True) + "\n")
    print(f"Locked {len(PATHS)} paths and 300 dev IDs in {OUT}")


if __name__ == "__main__":
    main()

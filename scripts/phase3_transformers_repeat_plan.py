"""Lock one accelerated Transformers dev-only repeat before any GPU call."""

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data/results"
TRACE = RESULTS / "dev_phase3_router_trace.csv"
TRACE_MANIFEST = RESULTS / "dev_phase3_router_trace_manifest.json"
OUT = RESULTS / "phase3_transformers_repeat_plan.json"
PRIVATE_INPUT = ROOT / "data/private/phase3_transformers_repeat_inputs.json"
ADAPTER = ROOT / "models/judge_sft_3epoch_seed0"
WHEEL = (
    "https://github.com/Dao-AILab/causal-conv1d/releases/download/v1.7.0/"
    "causal_conv1d-1.7.0%2Bcu12torch2.10cxx11abiTRUE-cp312-cp312-linux_x86_64.whl"
    "#sha256=8e81f8c76435ad31aa41edc6c0c9d26de971a293b190183d2816da71547614d7"
)
PACKAGES = (
    "torch==2.10.0",
    "transformers==5.20.2",
    "peft==0.21.2",
    "flash-linear-attention==0.6.0",
    WHEEL,
)
INPUTS = (
    "data/pairs/dev_recall.csv",
    "data/pairs/dev_attacked.csv",
    "data/pairs/dev_panel.csv",
    "data/results/dev_phase3_router_trace.csv",
    "data/results/dev_phase3_router_trace_manifest.json",
    "data/results/qwen_d028_3epoch/dev_candidates.csv",
    "data/results/qwen_base_reference.json",
    "scripts/modal_phase3_transformers_repeat.py",
    "scripts/phase3_transformers_repeat_worker.py",
    "scripts/phase3_transformers_repeat_report.py",
    "scripts/phase3_transformers_repeat_plan.py",
    "scripts/phase3_router_policy.py",
    "src/atlas/__init__.py",
    "src/atlas/encoder.py",
    "src/atlas/judge.py",
)
REMOTE_UPLOAD = (
    "data/private/phase3_transformers_repeat_inputs.json",
    "data/results/phase3_transformers_repeat_plan.json",
    "scripts/phase3_transformers_repeat_plan.py",
    "scripts/phase3_transformers_repeat_worker.py",
    "src/atlas/__init__.py",
    "src/atlas/encoder.py",
    "src/atlas/judge.py",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    for path in (OUT, PRIVATE_INPUT):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite {path}")
    manifest = json.loads(TRACE_MANIFEST.read_text())
    if sha256(TRACE) != manifest["trace_sha256"]:
        raise ValueError("The saved D-038 dev trace changed")
    with TRACE.open(newline="") as source:
        rows = list(csv.DictReader(source))
    routed = [row for row in rows if row["judge_requested"] == "True"]
    ids = sorted(row["id"] for row in routed)
    negatives = sorted(row["id"] for row in routed if row["kind"] == "negatives")
    if (
        len(rows) != sum(manifest["counts"].values())
        or len(ids) != len(set(ids))
        or len(routed) != 3704
        or len(negatives) != 422
        or sum(
            row["kind"] == "negatives"
            and row["judge_requested"] == "False"
            and row["status"] == "alert"
            for row in rows
        )
        != 0
    ):
        raise ValueError("The saved D-038 routed dev cohort changed")
    wanted = set(ids)
    queries = {}
    for relative, id_key, text_key in (
        (INPUTS[0], "pair_id", "query"),
        (INPUTS[1], "attacked_id", "query_attacked"),
        (INPUTS[2], "name_id", "query"),
    ):
        with (ROOT / relative).open(newline="") as source:
            for row in csv.DictReader(source):
                query_id = row[id_key]
                if query_id in wanted:
                    if query_id in queries:
                        raise ValueError(f"Duplicate dev query ID: {query_id}")
                    queries[query_id] = row[text_key]
    if set(queries) != wanted:
        raise ValueError("Missing routed dev query")
    candidates = {query_id: [] for query_id in ids}
    with (ROOT / INPUTS[5]).open(newline="") as source:
        for row in csv.DictReader(source):
            query_id = row["id"]
            if query_id in candidates:
                if int(row["rank"]) != len(candidates[query_id]) + 1:
                    raise ValueError(f"Invalid shortlist rank for {query_id}")
                candidates[query_id].append(row["candidate"])
    if any(len(names) != 5 for names in candidates.values()):
        raise ValueError("A routed dev shortlist is incomplete")
    base = json.loads((ROOT / INPUTS[6]).read_text())
    PRIVATE_INPUT.parent.mkdir(parents=True, exist_ok=True)
    PRIVATE_INPUT.write_text(
        json.dumps(
            {
                "base": base,
                "rows": [
                    {"id": query_id, "query": queries[query_id], "candidates": candidates[query_id]}
                    for query_id in ids
                ],
            },
            sort_keys=True,
        )
        + "\n"
    )
    files = [*INPUTS]
    files.append(str(PRIVATE_INPUT.relative_to(ROOT)))
    files.extend(
        str(path.relative_to(ROOT)) for path in sorted(ADAPTER.iterdir()) if path.is_file()
    )
    plan = {
        "scope": "Three independent accelerated Transformers starts on saved routed dev names only",
        "query_ids": ids,
        "routed_negative_ids": negatives,
        "policy": manifest["policy"],
        "independent_model_processes": 3,
        "acceptance": {
            "decision_flips_vs_original_dev_trace": 0,
            "decision_flips_between_processes": 0,
            "maximum_false_alerts_on_2933_dev_negatives_each_process": 29,
            "cutoff_refit_allowed": False,
            "accelerated_conv_required": True,
        },
        "image_packages": PACKAGES,
        "file_sha256": {relative: sha256(ROOT / relative) for relative in files},
    }
    OUT.write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n")
    print(f"Locked {len(ids)} routed dev queries, including {len(negatives)} negatives")


if __name__ == "__main__":
    main()

"""Freeze dev queries and zero-flip acceptance for float32-head serving repeats."""

import csv
import json
from pathlib import Path

from scripts.phase3_dev_router import sha256

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data/results"
TRACE = RESULTS / "dev_phase3_router_fp32_trace.csv"
COMPARISON = RESULTS / "dev_phase3_router_fp32_comparison.json"
RAW = RESULTS / "phase3_vllm_fp32_full_dev.json"
OUT = RESULTS / "phase3_fp32_repeat_plan.json"
NEAR_RADIUS = 0.25
REPEATS = 3


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUT}")
    comparison = json.loads(COMPARISON.read_text())
    raw = json.loads(RAW.read_text())
    rows = list(csv.DictReader(TRACE.open(newline="")))
    policy = comparison["systems"]["3epoch"]["router"]["policy"]
    cutoff = policy["judge_threshold"]
    if (
        comparison["selected_router"] != "3epoch"
        or raw["status"] != "scored"
        or raw["head_dtype"] != "float32"
        or comparison["trace_sha256"] != sha256(TRACE)
        or len(rows) != sum(comparison["counts"].values())
        or raw["query_count"] != 10597
    ):
        raise ValueError("The saved float32-head comparison or trace changed")
    negatives = sorted(
        row["id"] for row in rows if row["kind"] == "negatives" and row["judge_requested"] == "True"
    )
    near = sorted(
        row["id"]
        for row in rows
        if row["judge_requested"] == "True"
        and abs(float(row["judge_score"]) - cutoff) <= NEAR_RADIUS
    )
    ids = sorted(set(negatives) | set(near))
    if len(negatives) != 422 or not near or not set(ids) <= raw["scores"]["3epoch"].keys():
        raise ValueError("The fixed dev repeat cohorts changed")
    paths = (TRACE, COMPARISON, RAW)
    OUT.write_text(
        json.dumps(
            {
                "scope": "Float32-head vLLM repeatability on fixed dev IDs only; no test inputs",
                "query_ids": ids,
                "routed_negative_ids": negatives,
                "near_cutoff_ids": near,
                "counts": {
                    "query_union": len(ids),
                    "routed_negatives": len(negatives),
                    "near_cutoff": len(near),
                },
                "policy": policy,
                "near_cutoff_radius": NEAR_RADIUS,
                "independent_server_starts": REPEATS,
                "acceptance": {
                    "decision_flips_vs_full_dev_or_between_repeats": 0,
                    "maximum_false_alerts_on_2933_dev_negatives_each_repeat": 29,
                    "cutoff_refit_allowed": False,
                },
                "input_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in paths},
                "script_sha256": sha256(Path(__file__)),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    print(f"Locked {len(ids)} float32-head dev queries ({len(near)} near cutoff)")


if __name__ == "__main__":
    main()

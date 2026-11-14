"""Freeze a dev-only query list and acceptance rule for BF16 serving repeats."""

import csv
import json
from pathlib import Path

from scripts.phase3_dev_router import sha256

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data/results"
TRACE = RESULTS / "dev_phase3_router_bf16_trace.csv"
CALIBRATION = RESULTS / "dev_phase3_router_bf16_calibration.json"
RAW = RESULTS / "phase3_vllm_bf16_full_dev.json"
AUDIT = RESULTS / "phase3_bf16_repeat_audit.json"
OUT = RESULTS / "phase3_bf16_repeat_plan.json"
NEAR_RADIUS = 0.25
REPEATS = 3


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUT}")
    calibration = json.loads(CALIBRATION.read_text())
    raw = json.loads(RAW.read_text())
    audit = json.loads(AUDIT.read_text())
    rows = list(csv.DictReader(TRACE.open(newline="")))
    policy = calibration["systems"]["3epoch"]["router"]["policy"]
    cutoff = policy["judge_threshold"]
    if (
        calibration["selected_router"] != "3epoch"
        or cutoff != 4.625
        or raw["status"] != "scored"
        or audit["systems"]["3epoch"]["max_abs_score_change"] > 0.251
    ):
        raise ValueError("The BF16 calibration or prior repeat audit changed")
    negatives = sorted(
        row["id"] for row in rows if row["kind"] == "negatives" and row["judge_requested"] == "True"
    )
    near = sorted(
        row["id"]
        for row in rows
        if row["judge_requested"] == "True"
        and abs(float(row["judge_score"]) - cutoff) <= NEAR_RADIUS
    )
    query_ids = sorted(set(negatives) | set(near) | {"A02967"})
    if len(negatives) != 422 or len(near) != 99 or "A02967" not in near:
        raise ValueError("The fixed dev repeat cohorts changed")
    if not set(query_ids) <= raw["scores"]["3epoch"].keys():
        raise ValueError("Missing baseline BF16 scores for repeat queries")
    paths = (TRACE, CALIBRATION, RAW, AUDIT)
    report = {
        "scope": "Pinned-service BF16 repeats on saved dev IDs only; no test inputs",
        "query_ids": query_ids,
        "routed_negative_ids": negatives,
        "near_cutoff_ids": near,
        "counts": {
            "query_union": len(query_ids),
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
    }
    OUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {OUT}: {len(query_ids)} dev queries")


if __name__ == "__main__":
    main()

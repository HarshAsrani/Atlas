"""Check three float32-head server starts against the fixed dev router policy."""

import csv
import json
import math
from collections import Counter
from pathlib import Path

from scripts.phase3_dev_router import sha256
from scripts.phase3_router_policy import RouterPolicy, decide

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data/results"
PLAN = RESULTS / "phase3_fp32_repeat_plan.json"
RAW = RESULTS / "phase3_vllm_fp32_repeat.json"
TRACE = RESULTS / "dev_phase3_router_fp32_trace.csv"
CALIBRATION = RESULTS / "dev_phase3_router_fp32_comparison.json"
OUT = RESULTS / "phase3_fp32_repeat_report.json"


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUT}")
    plan = json.loads(PLAN.read_text())
    raw = json.loads(RAW.read_text())
    calibration = json.loads(CALIBRATION.read_text())
    rows = list(csv.DictReader(TRACE.open(newline="")))
    trace = {row["id"]: row for row in rows}
    ids = plan["query_ids"]
    negatives = set(plan["routed_negative_ids"])
    if (
        raw["status"] != "scored"
        or raw["plan_sha256"] != sha256(PLAN)
        or raw["head_dtype"] != "float32"
        or len(raw["repeats"]) != plan["independent_server_starts"]
        or len(trace) != len(rows)
        or not set(ids) <= trace.keys()
        or negatives
        != {
            row["id"]
            for row in rows
            if row["kind"] == "negatives" and row["judge_requested"] == "True"
        }
    ):
        raise ValueError("Float32-head repeat outputs do not match the frozen plan and trace")
    settings = plan["policy"]
    policy = RouterPolicy(
        settings["encoder_threshold"],
        settings["radius"],
        settings["judge_threshold"],
        settings["judge_flags_all_routed"],
    )
    if settings != calibration["systems"]["3epoch"]["router"]["policy"]:
        raise ValueError("The selected float32-head router policy changed")

    per_repeat = []
    decision_maps = []
    for index, repeat in enumerate(raw["repeats"], 1):
        scores = repeat["scores"]
        if set(scores) != set(ids) or not all(math.isfinite(v) for v in scores.values()):
            raise ValueError(f"Repeat {index} has missing, extra, or nonfinite scores")
        decisions = {}
        flips = []
        drifts = []
        for query_id in ids:
            row = trace[query_id]
            score = round(scores[query_id], 4)
            decision = decide(float(row["encoder_score"]), score, policy)
            decisions[query_id] = decision.status
            if decision.status != row["status"]:
                flips.append(
                    {
                        "id": query_id,
                        "kind": row["kind"],
                        "baseline_status": row["status"],
                        "repeat_status": decision.status,
                        "baseline_score": float(row["judge_score"]),
                        "repeat_score": score,
                    }
                )
            drifts.append(abs(score - float(row["judge_score"])))
        false_alerts = calibration["encoder_auto_false_alerts"] + sum(
            decisions[query_id] == "alert" for query_id in negatives
        )
        per_repeat.append(
            {
                "server_start": index,
                "ready_seconds": repeat["ready_seconds"],
                "false_alerts_on_2933_dev_negatives": false_alerts,
                "max_abs_score_drift_vs_full_dev": max(drifts),
                "mean_abs_score_drift_vs_full_dev": sum(drifts) / len(drifts),
                "decision_flips_vs_full_dev": flips,
                "flip_counts_by_kind": dict(sorted(Counter(row["kind"] for row in flips).items())),
            }
        )
        decision_maps.append(decisions)
    pairwise_flips = {
        f"{left + 1}_vs_{right + 1}": sorted(
            query_id
            for query_id in ids
            if decision_maps[left][query_id] != decision_maps[right][query_id]
        )
        for left in range(len(decision_maps))
        for right in range(left + 1, len(decision_maps))
    }
    gate = plan["acceptance"]
    passed = (
        all(not item["decision_flips_vs_full_dev"] for item in per_repeat)
        and all(not value for value in pairwise_flips.values())
        and all(
            item["false_alerts_on_2933_dev_negatives"]
            <= gate["maximum_false_alerts_on_2933_dev_negatives_each_repeat"]
            for item in per_repeat
        )
    )
    inputs = (PLAN, RAW, TRACE, CALIBRATION)
    report = {
        "status": "passed" if passed else "failed",
        "scope": "Fixed-cutoff float32-head dev repeatability; no test scoring or threshold fit",
        "counts": plan["counts"],
        "acceptance": gate,
        "per_repeat": per_repeat,
        "pairwise_decision_flip_ids": pairwise_flips,
        "input_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in inputs},
        "script_sha256": sha256(Path(__file__)),
    }
    OUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {OUT}: {report['status']}")


if __name__ == "__main__":
    main()

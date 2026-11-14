"""Apply the locked D-038 cutoff to three accelerated Transformers dev starts."""

import csv
import json
import math
from pathlib import Path

from scripts.phase3_router_policy import RouterPolicy, decide
from scripts.phase3_transformers_repeat_plan import RESULTS, ROOT, TRACE, sha256

PLAN = RESULTS / "phase3_transformers_repeat_plan.json"
RAW = RESULTS / "phase3_transformers_repeat_raw.json"
OUT = RESULTS / "phase3_transformers_repeat_report.json"


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUT}")
    plan = json.loads(PLAN.read_text())
    raw = json.loads(RAW.read_text())
    if raw["status"] != "scored" or raw["plan_sha256"] != sha256(PLAN):
        raise ValueError("The scored output does not match the locked dev plan")
    for relative, expected in plan["file_sha256"].items():
        if sha256(ROOT / relative) != expected:
            raise ValueError(f"Locked input changed: {relative}")
    with TRACE.open(newline="") as source:
        rows = list(csv.DictReader(source))
    trace = {row["id"]: row for row in rows}
    ids = plan["query_ids"]
    if (
        len(trace) != len(rows)
        or len(raw["starts"]) != plan["independent_model_processes"]
        or set(ids) != {row["id"] for row in rows if row["judge_requested"] == "True"}
        or set(plan["routed_negative_ids"])
        != {
            row["id"]
            for row in rows
            if row["kind"] == "negatives" and row["judge_requested"] == "True"
        }
    ):
        raise ValueError("The saved dev cohorts or process count changed")
    settings = plan["policy"]
    policy = RouterPolicy(
        settings["encoder_threshold"], settings["radius"], settings["judge_threshold"]
    )
    decisions = []
    starts = []
    for index, start in enumerate(raw["starts"], 1):
        scores = start["scores"]
        if set(scores) != set(ids) or not all(math.isfinite(value) for value in scores.values()):
            raise ValueError(f"Start {index} has missing or nonfinite scores")
        status = {
            query_id: decide(
                float(trace[query_id]["encoder_score"]), round(scores[query_id], 4), policy
            ).status
            for query_id in ids
        }
        decisions.append(status)
        flips = sorted(
            query_id for query_id in ids if status[query_id] != trace[query_id]["status"]
        )
        false_alerts = sum(status[query_id] == "alert" for query_id in plan["routed_negative_ids"])
        starts.append(
            {
                "model_process": index,
                "decision_flips_vs_original_trace": flips,
                "false_alerts_on_2933_dev_negatives": false_alerts,
                "setup_seconds": start["setup_seconds"],
                "score_seconds": start["score_seconds"],
                "runtime": start["runtime"],
            }
        )
    pairwise = {
        f"{left + 1}_vs_{right + 1}": sorted(
            query_id for query_id in ids if decisions[left][query_id] != decisions[right][query_id]
        )
        for left in range(len(decisions))
        for right in range(left + 1, len(decisions))
    }
    gate = plan["acceptance"]
    passed = (
        all(
            len(start["decision_flips_vs_original_trace"])
            <= gate["decision_flips_vs_original_dev_trace"]
            for start in starts
        )
        and all(len(ids) <= gate["decision_flips_between_processes"] for ids in pairwise.values())
        and all(
            start["false_alerts_on_2933_dev_negatives"]
            <= gate["maximum_false_alerts_on_2933_dev_negatives_each_process"]
            for start in starts
        )
    )
    result = {
        "status": "passed" if passed else "failed",
        "scope": "Fixed D-038 cutoff, accelerated Transformers dev repeatability only",
        "starts": starts,
        "pairwise_decision_flip_ids": pairwise,
        "acceptance": gate,
        "input_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in (PLAN, RAW, TRACE)},
        "script_sha256": sha256(Path(__file__)),
    }
    OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(f"Saved {OUT}: {result['status']}")


if __name__ == "__main__":
    main()

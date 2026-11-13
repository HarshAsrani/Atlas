"""Audit repeated BF16 dev scores at fixed, already fitted router cutoffs."""

import csv
import json
import math
from collections import Counter
from pathlib import Path

from scripts.phase3_dev_router import sha256
from scripts.phase3_router_policy import RouterPolicy, decide

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data/results"
FIRST = RESULTS / "phase3_vllm_dev_parity.json"
FULL = RESULTS / "phase3_vllm_bf16_full_dev.json"
CALIBRATION = RESULTS / "dev_phase3_router_bf16_calibration.json"
TRACE = RESULTS / "dev_phase3_router_bf16_trace.csv"
OUT = RESULTS / "phase3_bf16_repeat_audit.json"


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUT}")
    first = json.loads(FIRST.read_text())
    full = json.loads(FULL.read_text())
    calibration = json.loads(CALIBRATION.read_text())
    trace_rows = list(csv.DictReader(TRACE.open(newline="")))
    trace = {row["id"]: row for row in trace_rows}
    sample = first["query_ids"]
    if (
        first["status"] != "failed"
        or full["status"] != "scored"
        or full["head_dtype"] != "bfloat16"
        or sample != full["sample_first_ids"]
        or len(sample) != len(set(sample))
        or len(trace) != len(trace_rows)
        or not set(sample) <= trace.keys()
    ):
        raise ValueError("Saved BF16 repeat inputs do not align")

    results = {}
    for epoch in ("1epoch", "3epoch"):
        prior_rows = first["adapters"][epoch]["samples"]
        prior = {row["id"]: float(row["score"]) for row in prior_rows}
        if len(prior) != len(prior_rows) or set(prior) != set(sample):
            raise ValueError(f"Incomplete {epoch} repeat sample")
        current = full["scores"][epoch]
        settings = calibration["systems"][epoch]["router"]["policy"]
        policy = RouterPolicy(
            settings["encoder_threshold"],
            settings["radius"],
            settings["judge_threshold"],
            settings["judge_flags_all_routed"],
        )
        changed_scores = Counter()
        alerts = Counter()
        shifts = []
        flips = []
        for query_id in sample:
            old_score = prior[query_id]
            new_score = current[query_id]
            if not (math.isfinite(old_score) and math.isfinite(new_score)):
                raise ValueError(f"Nonfinite score for {query_id}")
            row = trace[query_id]
            encoder = float(row["encoder_score"])
            old_decision = decide(encoder, old_score, policy)
            new_decision = decide(encoder, new_score, policy)
            if epoch == "3epoch" and new_decision.status != row["status"]:
                raise ValueError(f"Saved BF16 trace disagrees with {query_id}")
            delta = new_score - old_score
            shifts.append(abs(delta))
            if abs(delta) > 1e-4:
                changed_scores[row["kind"]] += 1
            for run, decision in (("first", old_decision), ("full", new_decision)):
                if decision.status == "alert":
                    alerts[f"{run}_{row['kind']}"] += 1
            if old_decision.status != new_decision.status:
                flips.append(
                    {
                        "id": query_id,
                        "kind": row["kind"],
                        "first_status": old_decision.status,
                        "full_status": new_decision.status,
                        "first_score": old_score,
                        "full_score": new_score,
                    }
                )
        results[epoch] = {
            "sample_count": len(sample),
            "changed_score_count_gt_1e_minus_4": sum(changed_scores.values()),
            "changed_scores_by_kind": dict(sorted(changed_scores.items())),
            "max_abs_score_change": max(shifts),
            "mean_abs_score_change": sum(shifts) / len(shifts),
            "alerts_in_sample": dict(sorted(alerts.items())),
            "decision_flips": flips,
        }

    inputs = (FIRST, FULL, CALIBRATION, TRACE)
    report = {
        "scope": "Saved 300-query BF16 repeat at fixed dev cutoffs; no inference or test data",
        "input_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in inputs},
        "script_sha256": sha256(Path(__file__)),
        "systems": results,
    }
    OUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()

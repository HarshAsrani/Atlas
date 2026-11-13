"""Fit a separate BF16-head router cutoff on the full corrected-high dev panel.

Reads saved dev scores only. Never scores a model or touches frozen test files.
"""

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

from scripts.phase3_dev_router import judge_cutoff, score_file, sha256
from scripts.phase3_router_policy import RouterPolicy, decide, needs_judge

from atlas.evalio import dropped_negatives, read_rows
from atlas.stats import threshold_at_fpr

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data/results"
PAIRS = ROOT / "data/pairs"
RAW = RESULTS / "phase3_vllm_bf16_full_dev.json"
OLD_BF16 = RESULTS / "phase3_vllm_dev_parity.json"
OLD_TRACE = RESULTS / "dev_phase3_router_trace.csv"
SELECTED = RESULTS / "dev_phase3_router_trace_manifest.json"
ENCODER = RESULTS / "dev_scores_f0w25_norm.csv"
LABELS = ROOT / "data/audit/dev_panel_labels.csv"
OUT = RESULTS / "dev_phase3_router_bf16_calibration.json"
TRACE = RESULTS / "dev_phase3_router_bf16_trace.csv"
FPR = 0.01


def rate(flags: list[bool]) -> float:
    return sum(flags) / len(flags)


def main() -> None:
    for path in (OUT, TRACE):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite {path}")
    raw = json.loads(RAW.read_text())
    if raw["status"] != "scored" or raw["head_dtype"] != "bfloat16":
        raise ValueError("Expected a completed full-dev BF16-head score report")
    selected = json.loads(SELECTED.read_text())
    if selected["policy"]["class_balanced_band_fraction"] != 0.3:
        raise ValueError("The selected D-038 band changed")

    dropped = dropped_negatives(LABELS, "high")
    cohorts = {
        "clean": [r for r in read_rows(PAIRS / "dev_recall.csv") if r["collision"] == "False"],
        "attacked": [r for r in read_rows(PAIRS / "dev_attacked.csv") if r["collision"] == "False"],
        "negatives": [
            r
            for r in read_rows(PAIRS / "dev_panel.csv")
            if r["collision"] == "False" and r["name_id"] not in dropped
        ],
    }
    if {kind: len(rows) for kind, rows in cohorts.items()} != selected["counts"]:
        raise ValueError("Corrected-high dev cohorts differ from the selected trace")
    ids = {
        "clean": [r["pair_id"] for r in cohorts["clean"]],
        "attacked": [r["attacked_id"] for r in cohorts["attacked"]],
        "negatives": [r["name_id"] for r in cohorts["negatives"]],
    }
    evaluated = set().union(*(set(values) for values in ids.values()))
    all_ids = {
        *(r["pair_id"] for r in read_rows(PAIRS / "dev_recall.csv")),
        *(r["attacked_id"] for r in read_rows(PAIRS / "dev_attacked.csv")),
        *(r["name_id"] for r in read_rows(PAIRS / "dev_panel.csv")),
    }
    if raw["query_count"] != len(all_ids) or set(raw["scores"]) != {"1epoch", "3epoch"}:
        raise ValueError("The full-dev BF16 score report has unexpected coverage")
    scores = {}
    for epoch, values in raw["scores"].items():
        if set(values) != all_ids or not all(math.isfinite(value) for value in values.values()):
            raise ValueError(f"Missing, extra, or invalid {epoch} BF16 scores")
        scores[epoch] = {query_id: round(value, 4) for query_id, value in values.items()}
    encoder = score_file(ENCODER, evaluated)
    enc_threshold = selected["policy"]["encoder_threshold"]
    radius = selected["policy"]["radius"]
    original_policy = RouterPolicy(enc_threshold, radius, selected["policy"]["judge_threshold"])
    allowed_fp = int(FPR * len(ids["negatives"]))
    auto_fp = sum(encoder[i] > enc_threshold + radius for i in ids["negatives"])
    if auto_fp > allowed_fp:
        raise ValueError("Encoder-only alerts exceed the dev FPR budget")

    systems = {}
    traces = {}
    for epoch, judge in scores.items():
        threshold = threshold_at_fpr([judge[i] for i in ids["negatives"]], FPR)
        standalone = {
            "threshold": threshold,
            "attacked_recall": rate([judge[i] > threshold for i in ids["attacked"]]),
            "clean_recall": rate([judge[i] > threshold for i in ids["clean"]]),
            "fpr": rate([judge[i] > threshold for i in ids["negatives"]]),
            "negative_ties_at_threshold": sum(judge[i] == threshold for i in ids["negatives"]),
        }
        routed_neg = [i for i in ids["negatives"] if needs_judge(encoder[i], original_policy)]
        cutoff, flag_all = judge_cutoff([judge[i] for i in routed_neg], allowed_fp - auto_fp)
        policy = RouterPolicy(enc_threshold, radius, cutoff, flag_all)
        trace = []
        for kind, rows in cohorts.items():
            for row, query_id in zip(rows, ids[kind], strict=True):
                decision = decide(encoder[query_id], judge[query_id], policy)
                trace.append(
                    {
                        "id": query_id,
                        "kind": kind,
                        "attack": row.get("attack", ""),
                        "encoder_score": encoder[query_id],
                        "judge_score": judge[query_id] if decision.judge_requested else "",
                        "status": decision.status,
                        "source": decision.source,
                        "judge_requested": decision.judge_requested,
                    }
                )
        traces[epoch] = trace
        by_kind = {kind: [r for r in trace if r["kind"] == kind] for kind in cohorts}
        per_attack: dict[str, list[bool]] = defaultdict(list)
        for row in by_kind["attacked"]:
            per_attack[row["attack"]].append(row["status"] == "alert")
        router = {
            "policy": {
                "encoder_threshold": enc_threshold,
                "radius": radius,
                "judge_threshold": cutoff,
                "judge_flags_all_routed": flag_all,
                "judge_unavailable": "unresolved/manual_review",
            },
            "attacked_recall": rate([r["status"] == "alert" for r in by_kind["attacked"]]),
            "clean_recall": rate([r["status"] == "alert" for r in by_kind["clean"]]),
            "fpr": rate([r["status"] == "alert" for r in by_kind["negatives"]]),
            "false_alerts": sum(r["status"] == "alert" for r in by_kind["negatives"]),
            "routed_negative_ties_at_judge_threshold": (
                sum(judge[i] == cutoff for i in routed_neg) if cutoff is not None else 0
            ),
            "judge_share": {
                kind: rate([r["judge_requested"] for r in rows]) for kind, rows in by_kind.items()
            },
            "per_attack": {attack: rate(flags) for attack, flags in sorted(per_attack.items())},
        }
        if router["false_alerts"] > allowed_fp or router["fpr"] > FPR:
            raise AssertionError("Recalibrated router exceeded the dev FPR budget")
        systems[epoch] = {"standalone": standalone, "router": router}

    old_trace = {row["id"]: row for row in read_rows(OLD_TRACE)}
    new_trace = traces["3epoch"]
    if set(old_trace) != {row["id"] for row in new_trace}:
        raise ValueError("BF16 and reference router traces cover different dev rows")
    changes = defaultdict(int)
    for row in new_trace:
        old = old_trace[row["id"]]
        if row["status"] != old["status"]:
            changes[f"{row['kind']}:{old['status']}->{row['status']}"] += 1

    old_bf16 = json.loads(OLD_BF16.read_text())
    repeat = {}
    for epoch, adapter in old_bf16["adapters"].items():
        prior = {row["id"]: row["score"] for row in adapter["samples"]}
        if set(prior) != set(raw["sample_first_ids"]):
            raise ValueError("The BF16 repeat does not cover the original timing sample")
        delta = [abs(raw["scores"][epoch][i] - prior[i]) for i in prior]
        repeat[epoch] = {"max_abs": max(delta), "mean_abs": sum(delta) / len(delta)}

    with TRACE.open("w", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(new_trace[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(new_trace)
    input_paths = (
        RAW,
        OLD_BF16,
        OLD_TRACE,
        SELECTED,
        ENCODER,
        LABELS,
        PAIRS / "dev_recall.csv",
        PAIRS / "dev_attacked.csv",
        PAIRS / "dev_panel.csv",
    )
    report = {
        "scope": "Full corrected-high dev calibration; fitted point estimates, no test scoring",
        "selected_router": "3epoch",
        "original_band_fraction": 0.3,
        "counts": {kind: len(values) for kind, values in ids.items()},
        "allowed_false_alerts": allowed_fp,
        "encoder_auto_false_alerts": auto_fp,
        "systems": systems,
        "selected_router_decision_changes_vs_reference": dict(sorted(changes.items())),
        "bf16_300_repeat_score_drift": repeat,
        "input_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in input_paths},
        "trace_sha256": sha256(TRACE),
        "script_sha256": sha256(Path(__file__).resolve()),
    }
    OUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {OUT} and {TRACE}")


if __name__ == "__main__":
    main()

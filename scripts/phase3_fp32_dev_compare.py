"""Compare saved float32-head and BF16-head full-dev scores; fit dev-only cutoff."""

import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from scripts.phase3_dev_router import judge_cutoff, score_file, sha256
from scripts.phase3_router_policy import RouterPolicy, decide, needs_judge

from atlas.evalio import dropped_negatives, read_rows
from atlas.stats import threshold_at_fpr

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data/results"
PAIRS = ROOT / "data/pairs"
FP32 = RESULTS / "phase3_vllm_fp32_full_dev.json"
BF16 = RESULTS / "phase3_vllm_bf16_full_dev.json"
BF16_CALIBRATION = RESULTS / "dev_phase3_router_bf16_calibration.json"
SELECTED = RESULTS / "dev_phase3_router_trace_manifest.json"
ENCODER = RESULTS / "dev_scores_f0w25_norm.csv"
LABELS = ROOT / "data/audit/dev_panel_labels.csv"
OUT = RESULTS / "dev_phase3_router_fp32_comparison.json"
TRACE = RESULTS / "dev_phase3_router_fp32_trace.csv"
FPR = 0.01


def rate(flags: list[bool]) -> float:
    return sum(flags) / len(flags)


def main() -> None:
    if OUT.exists() or TRACE.exists():
        raise FileExistsError("Refusing to overwrite a float32-head dev comparison artifact")
    fp32 = json.loads(FP32.read_text())
    bf16 = json.loads(BF16.read_text())
    prior = json.loads(BF16_CALIBRATION.read_text())
    selected = json.loads(SELECTED.read_text())
    if (
        fp32["status"] != "scored"
        or fp32["head_dtype"] != "float32"
        or fp32["bf16_reference_sha256"] != sha256(BF16)
        or bf16["head_dtype"] != "bfloat16"
        or selected["policy"]["class_balanced_band_fraction"] != 0.3
        or prior["selected_router"] != "3epoch"
    ):
        raise ValueError("The full-dev score reports or fixed router band are not aligned")
    for field in ("model", "revision", "tokenizer_revision", "label_token_ids"):
        if fp32[field] != bf16[field]:
            raise ValueError(f"Float32 and BF16 base metadata differ: {field}")
    if any(
        bf16["input_sha256"].get(path) != digest
        for path, digest in fp32["input_sha256"].items()
        if path != "scripts/modal_phase3_fp32_dev.py"
    ):
        raise ValueError("Float32 and BF16 input hashes differ")

    dropped = dropped_negatives(LABELS, "high")
    cohorts = {
        "clean": [
            row for row in read_rows(PAIRS / "dev_recall.csv") if row["collision"] == "False"
        ],
        "attacked": [
            row for row in read_rows(PAIRS / "dev_attacked.csv") if row["collision"] == "False"
        ],
        "negatives": [
            row
            for row in read_rows(PAIRS / "dev_panel.csv")
            if row["collision"] == "False" and row["name_id"] not in dropped
        ],
    }
    if {kind: len(rows) for kind, rows in cohorts.items()} != selected["counts"]:
        raise ValueError("Corrected-high dev cohort sizes changed")
    ids = {
        "clean": [row["pair_id"] for row in cohorts["clean"]],
        "attacked": [row["attacked_id"] for row in cohorts["attacked"]],
        "negatives": [row["name_id"] for row in cohorts["negatives"]],
    }
    all_ids = set().union(*(set(values) for values in ids.values()))
    all_ids |= set(fp32["scores"]["3epoch"])
    if (
        fp32["query_count"] != 10597
        or bf16["query_count"] != 10597
        or set(fp32["scores"]) != {"1epoch", "3epoch"}
        or set(bf16["scores"]) != {"1epoch", "3epoch"}
        or len(all_ids) != 10597
    ):
        raise ValueError("Full-dev score coverage differs")
    for epoch in ("1epoch", "3epoch"):
        if (
            set(fp32["scores"][epoch]) != all_ids
            or set(bf16["scores"][epoch]) != all_ids
            or not all(math.isfinite(value) for value in fp32["scores"][epoch].values())
            or fp32["sample_on_sixteenth_grid"][epoch] == 300
        ):
            raise ValueError(f"Invalid or BF16-grid float32 scores for {epoch}")
    encoder = score_file(ENCODER, set().union(*(set(values) for values in ids.values())))
    enc_threshold = selected["policy"]["encoder_threshold"]
    radius = selected["policy"]["radius"]
    if any(
        prior["systems"][epoch]["router"]["policy"][field] != value
        for epoch in ("1epoch", "3epoch")
        for field, value in (("encoder_threshold", enc_threshold), ("radius", radius))
    ):
        raise ValueError("The BF16 comparison used a different encoder band")
    allowed_fp = int(FPR * len(ids["negatives"]))
    auto_fp = sum(encoder[query_id] > enc_threshold + radius for query_id in ids["negatives"])
    if auto_fp > allowed_fp:
        raise ValueError("Encoder auto-alerts exceed the 1% dev budget")
    routed_neg = [
        query_id
        for query_id in ids["negatives"]
        if needs_judge(
            encoder[query_id],
            RouterPolicy(enc_threshold, radius, selected["policy"]["judge_threshold"]),
        )
    ]

    systems = {}
    selected_trace = []
    for epoch in ("1epoch", "3epoch"):
        judge = {key: round(value, 4) for key, value in fp32["scores"][epoch].items()}
        bf_judge = {key: round(value, 4) for key, value in bf16["scores"][epoch].items()}
        cutoff, flag_all = judge_cutoff([judge[i] for i in routed_neg], allowed_fp - auto_fp)
        policy = RouterPolicy(enc_threshold, radius, cutoff, flag_all)
        bf_settings = prior["systems"][epoch]["router"]["policy"]
        bf_policy = RouterPolicy(
            bf_settings["encoder_threshold"],
            bf_settings["radius"],
            bf_settings["judge_threshold"],
            bf_settings["judge_flags_all_routed"],
        )
        trace = []
        changes = Counter()
        for kind, rows in cohorts.items():
            for row, query_id in zip(rows, ids[kind], strict=True):
                decision = decide(encoder[query_id], judge[query_id], policy)
                bf_decision = decide(encoder[query_id], bf_judge[query_id], bf_policy)
                if decision.status != bf_decision.status:
                    changes[f"{kind}:{bf_decision.status}->{decision.status}"] += 1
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
        by_kind = {kind: [row for row in trace if row["kind"] == kind] for kind in cohorts}
        per_attack: dict[str, list[bool]] = defaultdict(list)
        for row in by_kind["attacked"]:
            per_attack[row["attack"]].append(row["status"] == "alert")
        standalone_cutoff = threshold_at_fpr([judge[i] for i in ids["negatives"]], FPR)
        drift = [abs(judge[i] - bf_judge[i]) for i in all_ids]
        router = {
            "policy": {
                "encoder_threshold": enc_threshold,
                "radius": radius,
                "judge_threshold": cutoff,
                "judge_flags_all_routed": flag_all,
                "judge_unavailable": "unresolved/manual_review",
            },
            "attacked_recall": rate([row["status"] == "alert" for row in by_kind["attacked"]]),
            "clean_recall": rate([row["status"] == "alert" for row in by_kind["clean"]]),
            "false_alerts": sum(row["status"] == "alert" for row in by_kind["negatives"]),
            "fpr": rate([row["status"] == "alert" for row in by_kind["negatives"]]),
            "routed_negative_ties_at_judge_threshold": sum(judge[i] == cutoff for i in routed_neg),
            "judge_share": {
                kind: rate([row["judge_requested"] for row in rows])
                for kind, rows in by_kind.items()
            },
            "per_attack": {attack: rate(flags) for attack, flags in sorted(per_attack.items())},
            "decision_changes_vs_bf16": dict(sorted(changes.items())),
        }
        if router["false_alerts"] > allowed_fp:
            raise AssertionError("Float32 router exceeded the fitted dev FPR budget")
        systems[epoch] = {
            "standalone": {
                "threshold": standalone_cutoff,
                "attacked_recall": rate([judge[i] > standalone_cutoff for i in ids["attacked"]]),
                "clean_recall": rate([judge[i] > standalone_cutoff for i in ids["clean"]]),
                "fpr": rate([judge[i] > standalone_cutoff for i in ids["negatives"]]),
            },
            "router": router,
            "score_drift_vs_bf16": {"mean_abs": sum(drift) / len(drift), "max_abs": max(drift)},
        }
        if epoch == "3epoch":
            selected_trace = trace

    with TRACE.open("x", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(selected_trace[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(selected_trace)
    inputs = (
        FP32,
        BF16,
        BF16_CALIBRATION,
        SELECTED,
        ENCODER,
        LABELS,
        PAIRS / "dev_recall.csv",
        PAIRS / "dev_attacked.csv",
        PAIRS / "dev_panel.csv",
    )
    report = {
        "status": "dev_comparison_only",
        "scope": "Float32 versus BF16 saved full-dev scores; dev-fitted thresholds, no test data",
        "selected_router": "3epoch",
        "counts": {kind: len(values) for kind, values in ids.items()},
        "allowed_false_alerts": allowed_fp,
        "encoder_auto_false_alerts": auto_fp,
        "systems": systems,
        "input_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in inputs},
        "trace_sha256": sha256(TRACE),
        "script_sha256": sha256(Path(__file__)),
    }
    OUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {OUT} and {TRACE}; dev comparison only")


if __name__ == "__main__":
    main()

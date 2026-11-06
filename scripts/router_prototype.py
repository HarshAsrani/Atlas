"""Sweep a dev-only encoder-to-judge uncertainty-band router.

Uses frozen `encoder_norm` and zero-shot Qwen scores on the same encoder_v1 top-5 shortlist.
The judge threshold is fit on corrected-high dev negatives for each fixed band. This is an
exploratory fit, not an unbiased performance estimate or a production policy.
"""

import argparse
import bisect
import json
from pathlib import Path

from atlas.evalio import dropped_negatives, load_scores, read_rows
from atlas.stats import alerts_per_10k, precision_at_prevalence, threshold_at_fpr


def _csv_floats(value: str) -> list[float]:
    return [float(x) for x in value.split(",")]


def _band_radius(pos_dist: list[float], neg_dist: list[float], fraction: float) -> float:
    """Radius around the encoder threshold covering a class-balanced dev fraction."""
    values = sorted(set(pos_dist + neg_dist))
    if fraction >= 1:
        return values[-1]
    for radius in values:
        covered = 0.5 * (
            bisect.bisect_right(pos_dist, radius) / len(pos_dist)
            + bisect.bisect_right(neg_dist, radius) / len(neg_dist)
        )
        if covered >= fraction:
            return radius
    return values[-1]


def _judge_threshold(
    scores: list[float], allowed_false_positives: int
) -> tuple[float | None, bool]:
    if not scores or allowed_false_positives >= len(scores):
        return None, True
    if allowed_false_positives <= 0:
        return max(scores), False
    return sorted(scores, reverse=True)[allowed_false_positives], False


def _decisions(encoder, judge, lower, upper, judge_threshold, judge_flags_all):
    out = []
    for e_score, j_score in zip(encoder, judge, strict=True):
        if e_score > upper:
            out.append(True)
        elif e_score < lower:
            out.append(False)
        else:
            out.append(judge_flags_all or j_score > judge_threshold)
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fpr", type=float, default=0.01)
    p.add_argument("--band-fractions", default="0,0.1,0.2,0.3,0.4,0.5,0.75,1")
    p.add_argument("--prevalences", default="0.001,0.01,0.05")
    p.add_argument("--encoder-cost-usd-per-1k", type=float)
    p.add_argument("--judge-cost-usd-per-query", type=float)
    p.add_argument("--encoder-p99-ms", type=float)
    p.add_argument("--judge-p99-ms", type=float)
    p.add_argument("--out", default="data/results/dev_router_prototype.json")
    args = p.parse_args()

    if not 0 < args.fpr < 1:
        p.error("--fpr must be between 0 and 1")
    fractions = _csv_floats(args.band_fractions)
    prevalences = _csv_floats(args.prevalences)
    if any(not 0 <= x <= 1 for x in fractions):
        p.error("band fractions must be between 0 and 1")
    if any(not 0 < x < 1 for x in prevalences):
        p.error("prevalences must be between 0 and 1")

    pairs_dir, results_dir = Path("data/pairs"), Path("data/results")
    keep = lambda row: row["collision"] == "False"  # noqa: E731
    clean = [r for r in read_rows(pairs_dir / "dev_recall.csv") if keep(r)]
    attacked = [r for r in read_rows(pairs_dir / "dev_attacked.csv") if keep(r)]
    dropped = dropped_negatives("data/audit/dev_panel_labels.csv", "high")
    negatives = [
        r for r in read_rows(pairs_dir / "dev_panel.csv") if keep(r) and r["name_id"] not in dropped
    ]

    enc = load_scores(results_dir, "dev", "encoder_norm")
    judge = load_scores(results_dir, "dev", "qwen35_2b")
    pos_e = [enc[r["attacked_id"]] for r in attacked]
    pos_j = [judge[r["attacked_id"]] for r in attacked]
    clean_e = [enc[r["pair_id"]] for r in clean]
    clean_j = [judge[r["pair_id"]] for r in clean]
    neg_e = [enc[r["name_id"]] for r in negatives]
    neg_j = [judge[r["name_id"]] for r in negatives]

    encoder_threshold = threshold_at_fpr(neg_e, args.fpr)
    pos_dist = sorted(abs(score - encoder_threshold) for score in pos_e)
    neg_dist = sorted(abs(score - encoder_threshold) for score in neg_e)
    allowed_fp = int(args.fpr * len(negatives))
    policies = []

    for requested_fraction in fractions:
        radius = _band_radius(pos_dist, neg_dist, requested_fraction)
        lower, upper = encoder_threshold - radius, encoder_threshold + radius
        routed_neg = [lower <= e <= upper for e in neg_e]
        auto_fp = sum(e > upper for e in neg_e)
        routed_neg_j = [j for j, route in zip(neg_j, routed_neg, strict=True) if route]
        judge_threshold, judge_flags_all = _judge_threshold(routed_neg_j, allowed_fp - auto_fp)

        pred = _decisions(pos_e, pos_j, lower, upper, judge_threshold, judge_flags_all)
        clean_pred = _decisions(clean_e, clean_j, lower, upper, judge_threshold, judge_flags_all)
        neg_pred = _decisions(neg_e, neg_j, lower, upper, judge_threshold, judge_flags_all)
        attacked_recall = sum(pred) / len(pred)
        clean_recall = sum(clean_pred) / len(clean_pred)
        achieved_fpr = sum(neg_pred) / len(neg_pred)
        route_pos_rate = sum(lower <= e <= upper for e in pos_e) / len(pos_e)
        route_neg_rate = sum(routed_neg) / len(routed_neg)

        traffic = {}
        for prevalence in prevalences:
            route_share = prevalence * route_pos_rate + (1 - prevalence) * route_neg_rate
            row = {
                "judge_share": route_share,
                "judge_queries_per_1000": 1000 * route_share,
                "judge_pair_evaluations_per_1000": 5000 * route_share,
                "alerts_per_10000": alerts_per_10k(attacked_recall, achieved_fpr, prevalence),
                "precision": precision_at_prevalence(attacked_recall, achieved_fpr, prevalence),
            }
            if (
                args.encoder_cost_usd_per_1k is not None
                and args.judge_cost_usd_per_query is not None
            ):
                row["blended_cost_usd_per_1000"] = (
                    args.encoder_cost_usd_per_1k
                    + row["judge_queries_per_1000"] * args.judge_cost_usd_per_query
                )
            traffic[f"{prevalence:.4%}"] = row

        latency = None
        if args.encoder_p99_ms is not None and args.judge_p99_ms is not None:
            latency = {
                "encoder_p99_ms": args.encoder_p99_ms,
                "judge_p99_ms": args.judge_p99_ms,
                "routed_path_conservative_sum_ms": args.encoder_p99_ms + args.judge_p99_ms,
                "note": "sum of path p99s is a conservative bound, not a measured routed p99",
            }

        policies.append(
            {
                "requested_class_balanced_band_fraction": requested_fraction,
                "realized_class_balanced_band_fraction": 0.5 * (route_pos_rate + route_neg_rate),
                "encoder_band_radius": radius,
                "encoder_band": [lower, upper],
                "judge_threshold": judge_threshold,
                "judge_flags_all_routed": judge_flags_all,
                "attacked_recall": attacked_recall,
                "clean_recall": clean_recall,
                "fpr": achieved_fpr,
                "judge_rate_on_attacked_positives": route_pos_rate,
                "judge_rate_on_negatives": route_neg_rate,
                "traffic_by_prevalence": traffic,
                "latency": latency,
            }
        )

    result = {
        "tag": "dev",
        "baseline": "encoder_norm",
        "judge": "qwen35_2b",
        "fpr_target": args.fpr,
        "negative_panel": "corrected_high",
        "negative_count": len(negatives),
        "attacked_positive_count": len(attacked),
        "clean_positive_count": len(clean),
        "encoder_threshold": encoder_threshold,
        "judge_candidates_per_query": 5,
        "shortlist_basis": (
            "dev_candidates.csv from encoder_v1; aligns with encoder_norm, "
            "not D-028 hardened encoder"
        ),
        "prevalence_scenarios_are_illustrative": prevalences,
        "policies": policies,
        "cost_note": (
            "USD remains null until measured per-query costs are supplied; "
            "pair counts are reported now"
        ),
        "selection_note": (
            "Dev-tuned exploratory Pareto only; do not treat these as held-out estimates "
            "or choose a production policy from them"
        ),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n")

    report_prevalence = min(prevalences, key=lambda x: abs(x - 0.01))
    report_key = f"{report_prevalence:.4%}"
    print(
        "band | attacked recall | clean recall | FPR | judge share at "
        f"{100 * report_prevalence:g}% prevalence"
    )
    for item in policies:
        share = item["traffic_by_prevalence"][report_key]["judge_share"]
        print(
            f"{item['requested_class_balanced_band_fraction']:.0%} | "
            f"{100 * item['attacked_recall']:.1f}% | {100 * item['clean_recall']:.1f}% | "
            f"{100 * item['fpr']:.2f}% | {100 * share:.1f}%"
        )
    print(f"wrote {out}")


if __name__ == "__main__":
    main()

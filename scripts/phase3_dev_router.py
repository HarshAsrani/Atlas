"""Compare saved, aligned dev scores and sweep a D-028-to-Qwen router. No inference."""

import bisect
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

from scripts.phase3_router_policy import RouterPolicy, decide

from atlas.evalio import dropped_negatives, read_rows
from atlas.stats import alerts_per_10k, precision_at_prevalence, threshold_at_fpr

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data/results"
PAIRS = ROOT / "data/pairs"
OUTPUT = RESULTS / "dev_phase3_router_sweep.json"
FPR = 0.01
BANDS = (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75, 1)
PREVALENCES = (0.001, 0.01, 0.05)
SYSTEMS = {
    "d028": RESULTS / "dev_scores_f0w25_norm.csv",
    "d028_f1": RESULTS / "dev_scores_f1w25_norm.csv",
    "d028_f2": RESULTS / "dev_scores_f2w25_norm.csv",
    **{
        f"mmbert_f{seed}": RESULTS / f"mmbert_challenger/dev_scores_mmbert_base_f{seed}w25_norm.csv"
        for seed in range(3)
    },
    "qwen_zero_shot": RESULTS / "qwen_d028_1epoch/dev_scores_qwen35_2b.csv",
    "qwen_1epoch": RESULTS / "qwen_d028_1epoch/dev_scores_qwen35_2b_sft.csv",
    "qwen_3epoch": RESULTS / "qwen_d028_3epoch/dev_scores_qwen35_2b_sft.csv",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def score_file(path: Path, ids: set[str]) -> dict[str, float]:
    rows = read_rows(path)
    scores = {r["id"]: float(r["score"]) for r in rows}
    if len(scores) != len(rows) or not all(math.isfinite(score) for score in scores.values()):
        raise ValueError(f"Duplicate IDs or nonfinite scores in {path}")
    if not ids <= scores.keys():
        raise ValueError(f"Missing {len(ids - scores.keys())} scores in {path}")
    return scores


def band_radius(pos: list[float], neg: list[float], threshold: float, fraction: float) -> float:
    """Smallest score distance reaching a class-balanced dev routing fraction."""
    p = sorted(abs(score - threshold) for score in pos)
    n = sorted(abs(score - threshold) for score in neg)
    for radius in sorted(set(p + n)):
        covered = (
            bisect.bisect_right(p, radius) / len(p) + bisect.bisect_right(n, radius) / len(n)
        ) / 2
        if covered >= fraction:
            return radius
    raise AssertionError("The maximum distance must cover all dev rows")


def judge_cutoff(scores: list[float], allowed: int) -> tuple[float | None, bool]:
    """Strict > cutoff admits at most `allowed` routed negative scores."""
    if allowed >= len(scores):
        return None, True
    if allowed <= 0:
        return max(scores, default=0.0), False
    return sorted(scores, reverse=True)[allowed], False


def decision_batch(
    ids: list[str],
    encoder: dict[str, float],
    judge: dict[str, float],
    policy: RouterPolicy,
) -> tuple[list[bool], float]:
    routed = [decide(encoder[i], judge[i], policy) for i in ids]
    return [row.status == "alert" for row in routed], sum(
        row.judge_requested for row in routed
    ) / len(routed)


def flagged_rate(values: dict[str, float], rows: list[str], threshold: float) -> float:
    return sum(values[i] > threshold for i in rows) / len(rows)


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUTPUT}")
    shortlist_1 = RESULTS / "qwen_d028_1epoch/dev_candidates.csv"
    shortlist_3 = RESULTS / "qwen_d028_3epoch/dev_candidates.csv"
    if sha256(shortlist_1) != sha256(shortlist_3):
        raise ValueError("The Qwen adapters did not use the same D-028 dev shortlist")

    clean_path = PAIRS / "dev_recall.csv"
    attacked_path = PAIRS / "dev_attacked.csv"
    panel_path = PAIRS / "dev_panel.csv"
    labels_path = ROOT / "data/audit/dev_panel_labels.csv"
    clean = [r for r in read_rows(clean_path) if r["collision"] == "False"]
    attacked = [r for r in read_rows(attacked_path) if r["collision"] == "False"]
    dropped = dropped_negatives(labels_path, "high")
    negatives = [
        r
        for r in read_rows(panel_path)
        if r["collision"] == "False" and r["name_id"] not in dropped
    ]
    cohorts = {
        "clean": [r["pair_id"] for r in clean],
        "attacked": [r["attacked_id"] for r in attacked],
        "negatives": [r["name_id"] for r in negatives],
    }
    ids = set().union(*(set(rows) for rows in cohorts.values()))
    scores = {system: score_file(path, ids) for system, path in SYSTEMS.items()}

    systems = {}
    for system, values in scores.items():
        threshold = threshold_at_fpr([values[i] for i in cohorts["negatives"]], FPR)
        systems[system] = {
            "threshold": threshold,
            "attacked_recall": flagged_rate(values, cohorts["attacked"], threshold),
            "clean_recall": flagged_rate(values, cohorts["clean"], threshold),
            "fpr": flagged_rate(values, cohorts["negatives"], threshold),
            "per_attack": {
                attack: flagged_rate(
                    values, [r["attacked_id"] for r in attacked if r["attack"] == attack], threshold
                )
                for attack in sorted({r["attack"] for r in attacked})
            },
        }

    enc = scores["d028"]
    enc_threshold = systems["d028"]["threshold"]
    pos_e = [enc[i] for i in cohorts["attacked"]]
    neg_e = [enc[i] for i in cohorts["negatives"]]
    allowed_fp = int(FPR * len(negatives))
    policies = {}
    for judge_name in ("qwen_1epoch", "qwen_3epoch"):
        judge = scores[judge_name]
        policies[judge_name] = []
        for fraction in BANDS:
            radius = band_radius(pos_e, neg_e, enc_threshold, fraction)
            routed_neg = [i for i in cohorts["negatives"] if abs(enc[i] - enc_threshold) <= radius]
            auto_fp = sum(enc[i] > enc_threshold + radius for i in cohorts["negatives"])
            cutoff, flag_all = judge_cutoff([judge[i] for i in routed_neg], allowed_fp - auto_fp)
            settings = (enc, judge, RouterPolicy(enc_threshold, radius, cutoff, flag_all))
            attack_flags, positive_judge_share = decision_batch(cohorts["attacked"], *settings)
            clean_flags, _ = decision_batch(cohorts["clean"], *settings)
            negative_flags, negative_judge_share = decision_batch(cohorts["negatives"], *settings)
            recall = sum(attack_flags) / len(attack_flags)
            fpr = sum(negative_flags) / len(negative_flags)
            if fpr > FPR:
                raise AssertionError("Router exceeded its dev FPR budget")
            policy = {
                "class_balanced_band_fraction_requested": fraction,
                "encoder_band_radius": radius,
                "judge_cutoff": cutoff,
                "judge_flags_all_routed": flag_all,
                "attacked_recall": recall,
                "clean_recall": sum(clean_flags) / len(clean_flags),
                "fpr": fpr,
                "judge_share_attacked": positive_judge_share,
                "judge_share_negatives": negative_judge_share,
                "judge_share_by_illustrative_prevalence": {},
                "per_attack": {},
            }
            for prevalence in PREVALENCES:
                share = prevalence * positive_judge_share + (1 - prevalence) * negative_judge_share
                policy["judge_share_by_illustrative_prevalence"][f"{prevalence:.3%}"] = {
                    "judge_share": share,
                    "judge_pairs_per_1000": 5000 * share,
                    "alerts_per_10000": alerts_per_10k(recall, fpr, prevalence),
                    "precision": precision_at_prevalence(recall, fpr, prevalence),
                }
            by_attack: dict[str, list[bool]] = defaultdict(list)
            for row, flag in zip(attacked, attack_flags, strict=True):
                by_attack[row["attack"]].append(flag)
            policy["per_attack"] = {
                attack: sum(flags) / len(flags) for attack, flags in by_attack.items()
            }
            policies[judge_name].append(policy)

    inputs = [
        clean_path,
        attacked_path,
        panel_path,
        labels_path,
        shortlist_1,
        *SYSTEMS.values(),
        ROOT / "scripts/phase3_router_policy.py",
        Path(__file__).resolve(),
    ]
    report = {
        "scope": "Dev-only fitted score replay; no model inference or test data",
        "panel": "corrected_high",
        "fpr_target": FPR,
        "counts": {cohort: len(rows) for cohort, rows in cohorts.items()},
        "candidate_list": (
            "D-028 fixed top five for every Qwen score and router; "
            "mmBERT and D-028 score the full list"
        ),
        "systems": systems,
        "router_policies": policies,
        "selection_status": "Unselected dev sweep; no deployed or test-validated policy",
        "cost_status": "Judge usage is a count, not measured latency or dollars",
        "input_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in inputs},
    }
    OUTPUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {OUTPUT}")
    for system, metrics in systems.items():
        print(
            f"{system}: attacked {metrics['attacked_recall']:.1%}, "
            f"clean {metrics['clean_recall']:.1%}, FPR {metrics['fpr']:.2%}"
        )
    for judge_name, rows in policies.items():
        print(judge_name)
        for row in rows:
            share = row["judge_share_by_illustrative_prevalence"]["1.000%"]["judge_share"]
            print(
                f"  band {row['class_balanced_band_fraction_requested']:.0%}: "
                f"attacked {row['attacked_recall']:.1%}, FPR {row['fpr']:.2%}, "
                f"judge share {share:.1%}"
            )


if __name__ == "__main__":
    main()

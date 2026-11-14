"""Tie-aware, paired exploratory metrics against raw Pairs v1 labels."""

import csv
import json
import math
import random
from collections import defaultdict
from pathlib import Path

from scripts.phase3_opensanctions_explore_split import PRIVATE_OUT, PUBLIC_OUT, ROOT
from scripts.phase3_opensanctions_pair_scores import METHODS, sha256
from scripts.phase3_opensanctions_review import SELECTION

SCORES = ROOT / "data/private/opensanctions_exploratory_scores"
OUT = ROOT / "data/results/phase3_opensanctions_exploratory_report.json"
SEED = 20261111
BOOTSTRAPS = 2000


def tie_aware_auc(labels: list[bool], scores: list[float]) -> tuple[float, int]:
    if len(labels) != len(scores) or not labels or any(not math.isfinite(s) for s in scores):
        raise ValueError("AUC inputs are missing or invalid")
    positives = sum(labels)
    negatives = len(labels) - positives
    if not positives or not negatives:
        raise ValueError("AUC requires both classes")
    ordered = sorted(zip(scores, labels, strict=True))
    below_negatives = 0
    wins = 0.0
    ties = 0
    index = 0
    while index < len(ordered):
        end = index + 1
        while end < len(ordered) and ordered[end][0] == ordered[index][0]:
            end += 1
        group_pos = sum(label for _, label in ordered[index:end])
        group_neg = end - index - group_pos
        wins += group_pos * below_negatives + group_pos * group_neg / 2
        ties += group_pos * group_neg
        below_negatives += group_neg
        index = end
    return wins / (positives * negatives), ties


def percentile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    index = probability * (len(ordered) - 1)
    lower = int(index)
    fraction = index - lower
    return ordered[lower] * (1 - fraction) + ordered[min(lower + 1, len(ordered) - 1)] * fraction


def read_scores(path: Path, expected_ids: list[str]) -> list[float]:
    with path.open(newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != ["pair_id", "score"]:
            raise ValueError(f"Unexpected score columns: {path}")
        rows = list(reader)
    if [row["pair_id"] for row in rows] != expected_ids:
        raise ValueError(f"Score IDs missing, duplicated, or out of order: {path}")
    values = [float(row["score"]) for row in rows]
    if any(not math.isfinite(value) for value in values):
        raise ValueError(f"Non-finite scores: {path}")
    return values


def report(rows: list[dict], scores_by_method: dict[str, list[float]]) -> dict:
    n = len(rows)
    if n != 2000 or any(len(scores) != n for scores in scores_by_method.values()):
        raise ValueError("Incomplete exploratory scores")
    by_group: dict[str, list[int]] = defaultdict(list)
    for index, row in enumerate(rows):
        by_group[row["name_group_id"]].append(index)
    group_ids = sorted(by_group)
    strata = ("person", "organization")
    labels = [row["upstream_judgement"] == "positive" for row in rows]
    positions = {
        stratum: [i for i, row in enumerate(rows) if row["stratum"] == stratum]
        for stratum in strata
    }
    result = {
        "bootstrap_seed": SEED,
        "bootstrap_replicates": BOOTSTRAPS,
        "bootstrap_unit": "exact normalized caption/alias allocation group",
        "name_group_count": len(group_ids),
        "by_stratum": {},
    }
    for stratum in strata:
        indices = positions[stratum]
        result["by_stratum"][stratum] = {
            "positive_pairs": sum(labels[i] for i in indices),
            "negative_pairs": sum(not labels[i] for i in indices),
            "methods": {},
        }
        for method, scores in scores_by_method.items():
            auc, ties = tie_aware_auc([labels[i] for i in indices], [scores[i] for i in indices])
            result["by_stratum"][stratum]["methods"][method] = {
                "tie_aware_auroc": auc,
                "cross_class_score_tie_pairs": ties,
            }
    rng = random.Random(SEED)
    replicate_auc: dict[tuple[str, str], list[float]] = defaultdict(list)
    for _ in range(BOOTSTRAPS):
        sampled = [i for _ in group_ids for i in by_group[rng.choice(group_ids)]]
        for stratum in strata:
            indices = [i for i in sampled if rows[i]["stratum"] == stratum]
            sample_labels = [labels[i] for i in indices]
            if not any(sample_labels) or all(sample_labels):
                raise ValueError("Bootstrap lost a class; revisit the fixed sampling rule")
            for method, scores in scores_by_method.items():
                replicate_auc[stratum, method].append(
                    tie_aware_auc(sample_labels, [scores[i] for i in indices])[0]
                )
    for stratum in strata:
        methods = result["by_stratum"][stratum]["methods"]
        baseline = replicate_auc[stratum, "d028_encoder"]
        for method in scores_by_method:
            values = replicate_auc[stratum, method]
            methods[method]["cluster_bootstrap_95_ci"] = [
                percentile(values, 0.025),
                percentile(values, 0.975),
            ]
            differences = [a - b for a, b in zip(values, baseline, strict=True)]
            methods[method]["minus_d028_auroc"] = (
                methods[method]["tie_aware_auroc"] - methods["d028_encoder"]["tie_aware_auroc"]
            )
            methods[method]["minus_d028_cluster_bootstrap_95_ci"] = [
                percentile(differences, 0.025),
                percentile(differences, 0.975),
            ]
    return result


def source_sensitivity(rows: list[dict], scores_by_method: dict[str, list[float]]) -> dict:
    selection = json.loads(SELECTION.read_text())
    sources = {item["pair_id"]: item["datasets"] for item in selection["selected_rows"]}
    if len(sources) != 8000 or any(row["pair_id"] not in sources for row in rows):
        raise ValueError("Candidate source metadata differs from the fixed selection")
    cohorts: dict[tuple[str, str], list[int]] = defaultdict(list)
    for index, row in enumerate(rows):
        for source in set(sources[row["pair_id"]]):
            cohorts[row["stratum"], source].append(index)
    output = {}
    for (stratum, source), indices in sorted(cohorts.items()):
        labels = [rows[i]["upstream_judgement"] == "positive" for i in indices]
        positives = sum(labels)
        negatives = len(labels) - positives
        if positives < 25 or negatives < 25:
            continue
        output[f"{stratum}:{source}"] = {
            "positive_pairs": positives,
            "negative_pairs": negatives,
            "tie_aware_auroc": {
                method: tie_aware_auc(labels, [scores[i] for i in indices])[0]
                for method, scores in scores_by_method.items()
            },
        }
    return output


def main() -> None:
    from scripts.phase3_opensanctions_explore_freeze import OUT as FREEZE
    from scripts.phase3_opensanctions_explore_freeze import verify

    verify(json.loads(FREEZE.read_text()))
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUT}")
    split = json.loads(PRIVATE_OUT.read_text())
    manifest = json.loads(PUBLIC_OUT.read_text())
    if manifest["private_split_sha256"] != sha256(PRIVATE_OUT):
        raise ValueError("Score-blind split changed")
    rows = split["exploratory_rows"]
    ids = [row["pair_id"] for row in rows]
    scores = {method: read_scores(SCORES / f"{method}.csv", ids) for method in METHODS}
    metrics = report(rows, scores)
    metrics["source_sensitivity"] = source_sensitivity(rows, scores)
    metrics.update(
        {
            "status": "exploratory_raw_upstream_label_comparison",
            "scope": "Name-only pair scores; no verified identity, router, or deployment FPR claim",
            "input_sha256": {
                "private_split": sha256(PRIVATE_OUT),
                "split_manifest": sha256(PUBLIC_OUT),
                "candidate_selection": sha256(SELECTION),
                **{f"score_{method}": sha256(SCORES / f"{method}.csv") for method in METHODS},
            },
            "score_file_count": len(METHODS),
            "script_sha256": sha256(Path(__file__)),
        }
    )
    OUT.write_text(json.dumps(metrics, indent=2, sort_keys=True) + "\n")
    print(f"Saved exploratory metrics for {len(rows)} pairs and {len(METHODS)} methods")


if __name__ == "__main__":
    main()

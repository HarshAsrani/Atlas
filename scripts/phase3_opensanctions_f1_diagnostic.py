"""Post-hoc, group-disjoint F1 diagnostic on the already scored Pairs v1 sample.

This does not change the locked AUROC study or open its 6,000-pair holdout.
Run: python3 scripts/phase3_opensanctions_f1_diagnostic.py
"""

import csv
import hashlib
import itertools
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPLIT = ROOT / "data/private/opensanctions_pairs_exploratory_split.json"
SCORES = ROOT / "data/private/opensanctions_exploratory_scores"
LOCKED = ROOT / "data/results/phase3_opensanctions_exploratory_report.json"
MANIFEST = ROOT / "data/results/phase3_opensanctions_exploratory_run_manifest.json"
OUT = ROOT / "data/results/phase3_opensanctions_f1_diagnostic.json"
FOLDS = 5


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fold(group_id: str) -> int:
    key = f"atlas-opensanctions-f1-diagnostic-v1|{group_id}".encode()
    return int.from_bytes(hashlib.sha256(key).digest()[:8], "big") % FOLDS


def fit_cutoff(values: list[tuple[float, bool]]) -> float:
    """Maximize training F1 with tied scores kept together; prefer the stricter cutoff on ties."""
    positives = sum(label for _, label in values)
    if not positives:
        raise ValueError("Training fold has no positives")
    tp = fp = 0
    best_f1, best_cutoff = 0.0, math.inf
    for score, group in itertools.groupby(sorted(values, reverse=True), key=lambda item: item[0]):
        labels = [label for _, label in group]
        tp += sum(labels)
        fp += len(labels) - sum(labels)
        f1 = 2 * tp / (positives + tp + fp)
        if f1 > best_f1:
            best_f1 = f1
            best_cutoff = math.nextafter(score, -math.inf)
    return best_cutoff


def main() -> None:
    locked = json.loads(LOCKED.read_text())
    manifest = json.loads(MANIFEST.read_text())
    if digest(SPLIT) != locked["input_sha256"]["private_split"]:
        raise ValueError("The exploratory split differs from the locked AUROC report")
    rows = json.loads(SPLIT.read_text())["exploratory_rows"]
    if len(rows) != 2000:
        raise ValueError("Expected the locked 2,000-pair exploratory cohort")
    ids = [row["pair_id"] for row in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate pair IDs")
    folds = [fold(row["name_group_id"]) for row in rows]
    labels = [row["upstream_judgement"] == "positive" for row in rows]
    result = {
        "status": "posthoc_exploratory_cross_fitted_f1",
        "scope": (
            "Raw upstream labels; balanced name pairs only; no deployed cutoff or holdout score"
        ),
        "protocol": (
            "Five SHA-256 allocation-group folds; fit a separate max-F1 cutoff on four folds "
            "per method and stratum, apply it to the fifth; strict > and tied scores stay together"
        ),
        "folds": FOLDS,
        "input_sha256": {"private_split": digest(SPLIT), "locked_auroc_report": digest(LOCKED)},
        "by_stratum": {},
    }
    for stratum in ("person", "organization"):
        indices = [i for i, row in enumerate(rows) if row["stratum"] == stratum]
        if any(
            not any(labels[i] for i in indices if folds[i] == k)
            or not any(not labels[i] for i in indices if folds[i] == k)
            for k in range(FOLDS)
        ):
            raise ValueError(f"Fold lost a class in {stratum}")
        result["by_stratum"][stratum] = {
            "positive_pairs": sum(labels[i] for i in indices),
            "negative_pairs": sum(not labels[i] for i in indices),
            "methods": {},
        }
    for method in manifest["methods"]:
        path = SCORES / f"{method}.csv"
        if digest(path) != locked["input_sha256"][f"score_{method}"]:
            raise ValueError(f"The saved {method} scores differ from the locked AUROC report")
        with path.open(newline="") as source:
            saved = list(csv.DictReader(source))
        if [row["pair_id"] for row in saved] != ids:
            raise ValueError(f"Missing, duplicate, or reordered {method} pair IDs")
        scores = [float(row["score"]) for row in saved]
        if any(not math.isfinite(score) for score in scores):
            raise ValueError(f"Non-finite {method} score")
        for stratum, entry in result["by_stratum"].items():
            indices = [i for i, row in enumerate(rows) if row["stratum"] == stratum]
            tp = fp = fn = tn = 0
            cutoffs = []
            for k in range(FOLDS):
                cutoff = fit_cutoff([(scores[i], labels[i]) for i in indices if folds[i] != k])
                cutoffs.append(cutoff)
                for i in indices:
                    if folds[i] != k:
                        continue
                    predicted = scores[i] > cutoff
                    if predicted and labels[i]:
                        tp += 1
                    elif predicted:
                        fp += 1
                    elif labels[i]:
                        fn += 1
                    else:
                        tn += 1
            if tp + fp + fn + tn != len(indices):
                raise ValueError("Cross-fitted predictions did not cover each pair once")
            entry["methods"][method] = {
                "f1": 2 * tp / (2 * tp + fp + fn),
                "precision": tp / (tp + fp) if tp + fp else 0.0,
                "recall": tp / (tp + fn),
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "tn": tn,
                "training_cutoffs": cutoffs,
            }
        result["input_sha256"][f"score_{method}"] = digest(path)
    result["script_sha256"] = digest(Path(__file__))
    OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(
        f"Saved post-hoc cross-fitted F1 for {len(rows)} pairs "
        f"and {len(manifest['methods'])} methods"
    )


if __name__ == "__main__":
    main()

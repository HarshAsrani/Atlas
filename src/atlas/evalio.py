"""Shared readers for the eval scripts: CSV rows, scored files, and the D-023 corrected panel."""

import csv
from pathlib import Path

CONFIDENT = ("high", "owner")  # label confidences that remove a negative from the gate panel


def read_rows(path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def load_scores(results_dir, tag: str, system: str) -> dict[str, float]:
    path = Path(results_dir) / f"{tag}_scores_{system}.csv"
    return {r["id"]: float(r["score"]) for r in read_rows(path)}


def guard_test_outputs(tag: str, out_dir, paths=()) -> None:
    """Keep the original Gate 3 outputs in place; supplemental runs get a new directory."""
    if tag != "test":
        return
    if Path(out_dir).resolve() == Path("data/results").resolve():
        raise SystemExit(
            "the original Gate 3 outputs are frozen; use a separate supplemental output directory"
        )
    existing = [str(path) for path in paths if Path(path).exists()]
    if existing:
        raise SystemExit(f"refusing to overwrite frozen test outputs: {', '.join(existing)}")


def dropped_negatives(labels_path, drop: str = "high") -> set[str]:
    """name_ids of panel negatives the audit labelled as the same entity (D-023).

    drop="high" removes high-confidence and owner labels (the gate input); "all" also removes the
    low-confidence ones; "none" removes nothing (the original panel).
    """
    if drop == "none":
        return set()
    sure = CONFIDENT + (("low",) if drop == "all" else ())
    return {
        r["name_id"]
        for r in read_rows(labels_path)
        if r["same_entity"] == "yes" and r["confidence"] in sure
    }


def query_items(pairs_dir, tag: str) -> list[tuple[str, str, str]]:
    """(id, kind, query) for every clean positive, attacked positive and panel negative."""
    d = Path(pairs_dir)
    return (
        [(r["pair_id"], "clean", r["query"]) for r in read_rows(d / f"{tag}_recall.csv")]
        + [
            (r["attacked_id"], "attacked", r["query_attacked"])
            for r in read_rows(d / f"{tag}_attacked.csv")
        ]
        + [(r["name_id"], "neg", r["query"]) for r in read_rows(d / f"{tag}_panel.csv")]
    )

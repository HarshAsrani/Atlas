"""Score the pinned OpenSanctions name-only matcher on D-028's saved dev top five."""

import argparse
import json
import math
import platform
import time
from collections import defaultdict
from importlib.metadata import version
from pathlib import Path

from scripts.phase3_ofac_fixture import (
    NOMENKLATURA_VERSION,
    SCORER_SHA256,
    UPSTREAM_REVISION,
    sha256,
)

from atlas.evalio import dropped_negatives, query_items, read_rows
from atlas.stats import threshold_at_fpr

ROOT = Path(__file__).resolve().parents[1]
PAIRS = ROOT / "data/pairs"
RESULTS = ROOT / "data/results"
SHORTLIST = RESULTS / "qwen_d028_1epoch/dev_candidates.csv"
SECOND_SHORTLIST = RESULTS / "qwen_d028_3epoch/dev_candidates.csv"
LABELS = ROOT / "data/audit/dev_panel_labels.csv"
OUT = RESULTS / "dev_phase3_ofac_shortlist.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(f"Refusing to overwrite {args.out}")
    from nomenklatura.matching.name_based import ofac

    if (
        version("nomenklatura") != NOMENKLATURA_VERSION
        or sha256(Path(ofac.__file__)) != SCORER_SHA256
    ):
        raise ValueError("Installed OpenSanctions scorer differs from the pinned source")
    if sha256(SHORTLIST) != sha256(SECOND_SHORTLIST):
        raise ValueError("One- and three-epoch D-028 dev shortlists differ")

    queries = query_items(PAIRS, "dev")
    names = {query_id: query for query_id, _, query in queries}
    if len(queries) != 10597 or len(names) != len(queries):
        raise ValueError("Expected 10,597 distinct saved dev queries")
    candidates = {query_id: [] for query_id in names}
    for row in read_rows(SHORTLIST):
        query_id = row["id"]
        if query_id not in candidates or int(row["rank"]) != len(candidates[query_id]) + 1:
            raise ValueError(f"Unexpected shortlist ID or rank: {query_id}")
        candidates[query_id].append(row["candidate"])
    if any(len(items) != 5 for items in candidates.values()):
        raise ValueError("Every saved D-028 dev shortlist must have five names")

    started = time.perf_counter()
    scores = {
        query_id: max(
            max(
                ofac._whole_string_score(names[query_id], candidate),
                ofac._per_token_score(names[query_id], candidate),
            )
            for candidate in candidates[query_id]
        )
        for query_id in names
    }
    seconds = time.perf_counter() - started
    if not all(math.isfinite(score) and 0 <= score <= 1 for score in scores.values()):
        raise ValueError("The OpenSanctions matcher returned an invalid score")

    dropped = dropped_negatives(LABELS, "high")
    clean = [r["pair_id"] for r in read_rows(PAIRS / "dev_recall.csv") if r["collision"] == "False"]
    attacked_rows = [r for r in read_rows(PAIRS / "dev_attacked.csv") if r["collision"] == "False"]
    attacked = [r["attacked_id"] for r in attacked_rows]
    negatives = [
        r["name_id"]
        for r in read_rows(PAIRS / "dev_panel.csv")
        if r["collision"] == "False" and r["name_id"] not in dropped
    ]
    threshold = threshold_at_fpr([scores[i] for i in negatives], 0.01)

    def flagged(ids: list[str]) -> float:
        return sum(scores[i] > threshold for i in ids) / len(ids)

    by_attack = defaultdict(list)
    for row in attacked_rows:
        by_attack[row["attack"]].append(row["attacked_id"])
    inputs = (
        SHORTLIST,
        SECOND_SHORTLIST,
        LABELS,
        PAIRS / "dev_recall.csv",
        PAIRS / "dev_attacked.csv",
        PAIRS / "dev_panel.csv",
    )
    report = {
        "scope": "Pinned OpenSanctions name scorer on saved D-028 dev top five; no test scores",
        "nomenklatura_version": NOMENKLATURA_VERSION,
        "nomenklatura_revision": UPSTREAM_REVISION,
        "scorer_source_sha256": SCORER_SHA256,
        "input_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in inputs},
        "script_sha256": sha256(Path(__file__).resolve()),
        "query_count": len(queries),
        "candidate_pair_count": 5 * len(queries),
        "seconds": seconds,
        "platform": platform.platform(),
        "counts": {"clean": len(clean), "attacked": len(attacked), "negatives": len(negatives)},
        "corrected_high_dev": {
            "threshold_at_1pct_fpr": threshold,
            "clean_recall": flagged(clean),
            "attacked_recall": flagged(attacked),
            "fpr": flagged(negatives),
            "false_alerts": sum(scores[i] > threshold for i in negatives),
            "negative_ties_at_threshold": sum(scores[i] == threshold for i in negatives),
            "per_attack": {attack: flagged(ids) for attack, ids in sorted(by_attack.items())},
            "alert_at_score_one": {
                "clean_recall": sum(scores[i] == 1 for i in clean) / len(clean),
                "attacked_recall": sum(scores[i] == 1 for i in attacked) / len(attacked),
                "fpr": sum(scores[i] == 1 for i in negatives) / len(negatives),
                "false_alerts": sum(scores[i] == 1 for i in negatives),
                "per_attack": {
                    attack: sum(scores[i] == 1 for i in ids) / len(ids)
                    for attack, ids in sorted(by_attack.items())
                },
            },
        },
        "scores": scores,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {args.out}")


if __name__ == "__main__":
    main()

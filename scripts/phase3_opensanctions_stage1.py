"""Make a 300-row blind first stage nested in the fixed 600-row review draw."""

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from scripts.phase3_dev_router import sha256
from scripts.phase3_opensanctions_review import (
    BLIND,
    KEY,
    MANIFEST,
    OWNER,
    PRIVATE,
    RESULTS,
    REVIEW_SEED,
    SELECTION,
)

STAGE_BLIND = PRIVATE / "opensanctions_pairs_stage1_blind.csv"
STAGE_KEY = PRIVATE / "opensanctions_pairs_stage1_key.csv"
STAGE_OWNER = PRIVATE / "opensanctions_pairs_stage1_owner_review.csv"
STAGE_MANIFEST = RESULTS / "phase3_opensanctions_pairs_stage1_manifest.json"
STAGE_COUNTS = {
    "person:positive": 100,
    "person:negative": 100,
    "organization:positive": 50,
    "organization:negative": 50,
}
FULL_COUNTS = {
    "person:positive": 200,
    "person:negative": 200,
    "organization:positive": 100,
    "organization:negative": 100,
}


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="") as source:
        reader = csv.DictReader(source)
        return list(reader.fieldnames or []), list(reader)


def hash_priority(pair_id: str) -> str:
    return hashlib.sha256(f"{REVIEW_SEED}\0{pair_id}".encode()).hexdigest()


def stage_ids(key: list[dict[str, str]]) -> set[str]:
    by_cell: dict[str, list[dict[str, str]]] = {}
    for row in key:
        cell = f"{row['stratum']}:{row['upstream_judgement']}"
        by_cell.setdefault(cell, []).append(row)
    if {cell: len(rows) for cell, rows in by_cell.items()} != FULL_COUNTS:
        raise ValueError("The fixed 600-row review draw changed")
    return {
        row["review_id"]
        for cell, count in STAGE_COUNTS.items()
        for row in sorted(by_cell[cell], key=lambda item: hash_priority(item["pair_id"]))[:count]
    }


def write_csv(path: Path, fields: list[str], rows: list[dict[str, str]]) -> None:
    with path.open("x", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    outputs = (STAGE_BLIND, STAGE_KEY, STAGE_OWNER, STAGE_MANIFEST)
    if any(path.exists() for path in outputs):
        raise FileExistsError("Refusing to overwrite a stage-one review artifact")
    full_manifest = json.loads(MANIFEST.read_text())
    if (
        full_manifest["status"] != "pending_score_blind_label_review"
        or full_manifest["blind_draft_sha256"] != sha256(BLIND)
        or full_manifest["private_key_sha256"] != sha256(KEY)
        or full_manifest["owner_draft_sha256"] != sha256(OWNER)
        or full_manifest["input_sha256"]["candidate_selection"] != sha256(SELECTION)
    ):
        raise ValueError("The original score-blind review draw changed")
    blind_fields, blind = read_csv(BLIND)
    key_fields, key = read_csv(KEY)
    owner_fields, owner = read_csv(OWNER)
    if any(
        any(value.strip() for field, value in row.items() if field != "review_id") for row in owner
    ):
        raise ValueError("The original 600-row owner sheet already has review entries")
    if (
        len(blind) != 600
        or len(key) != 600
        or len(owner) != 600
        or [row["review_id"] for row in blind] != [row["review_id"] for row in key]
        or [row["review_id"] for row in key] != [row["review_id"] for row in owner]
        or any(a["pair_id"] != b["pair_id"] for a, b in zip(blind, key, strict=True))
    ):
        raise ValueError("Original blind, key, and owner rows are not aligned")
    selected = stage_ids(key)
    stage_blind = [row for row in blind if row["review_id"] in selected]
    stage_key = [row for row in key if row["review_id"] in selected]
    stage_owner = [{"review_id": row["review_id"]} for row in stage_blind]
    if len(stage_blind) != 300 or len({row["pair_id"] for row in stage_blind}) != 300:
        raise ValueError("Stage one is not 300 distinct pairs")
    write_csv(STAGE_BLIND, blind_fields, stage_blind)
    write_csv(STAGE_KEY, key_fields, stage_key)
    write_csv(STAGE_OWNER, owner_fields, stage_owner)

    selection = json.loads(SELECTION.read_text())
    by_pair = {row["pair_id"]: row for row in selection["selected_rows"]}
    source_presence: dict[str, Counter[str]] = {}
    for row in stage_key:
        cell = f"{row['stratum']}:{row['upstream_judgement']}"
        source_presence.setdefault(cell, Counter()).update(by_pair[row["pair_id"]]["datasets"])
    manifest = {
        "status": "stage1_score_blind_review_pending",
        "scope": "300 nested score-blind pair IDs; no model scores or raw gated names",
        "review_seed": REVIEW_SEED,
        "review_count": len(stage_blind),
        "counts_by_cell": STAGE_COUNTS,
        "reserve_counts_by_cell": {
            cell: FULL_COUNTS[cell] - count for cell, count in STAGE_COUNTS.items()
        },
        "inclusion_probability_by_cell": {
            "person:positive": "100/3000",
            "person:negative": "100/3000",
            "organization:positive": "50/1000",
            "organization:negative": "50/1000",
        },
        "stage1_review_ids": [row["review_id"] for row in stage_blind],
        "source_presence_by_cell": {
            cell: dict(sorted(counts.items())) for cell, counts in sorted(source_presence.items())
        },
        "input_sha256": {
            "candidate_selection": sha256(SELECTION),
            "full_review_manifest": sha256(MANIFEST),
            "full_blind_worksheet": sha256(BLIND),
            "full_private_key": sha256(KEY),
        },
        "blind_draft_sha256": sha256(STAGE_BLIND),
        "private_key_sha256": sha256(STAGE_KEY),
        "owner_draft_sha256": sha256(STAGE_OWNER),
        "script_sha256": sha256(Path(__file__)),
    }
    STAGE_MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(f"Saved nested score-blind first-stage review: {len(stage_blind)} rows")


if __name__ == "__main__":
    main()

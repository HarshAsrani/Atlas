"""Validate the private score-blind label review without scoring external pairs."""

import csv
import json
from collections import Counter
from pathlib import Path

from scripts.phase3_dev_router import sha256
from scripts.phase3_opensanctions_review import MANIFEST as FULL_MANIFEST
from scripts.phase3_opensanctions_review import RESULTS, SELECTION
from scripts.phase3_opensanctions_stage1 import (
    FULL_COUNTS,
    STAGE_BLIND,
    STAGE_COUNTS,
    STAGE_KEY,
    STAGE_MANIFEST,
    STAGE_OWNER,
)

OUT = RESULTS / "phase3_opensanctions_pairs_stage1_audit.json"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


def validate_rows(
    blind: list[dict[str, str]],
    key: list[dict[str, str]],
    owner: list[dict[str, str]],
    expected_counts: dict[str, int] = FULL_COUNTS,
) -> dict:
    expected_rows = sum(expected_counts.values())
    if len(blind) != len(key) or len(key) != len(owner) or len(owner) != expected_rows:
        raise ValueError(f"Blind, key, and owner review must each contain {expected_rows} rows")
    blind_ids = [row["review_id"] for row in blind]
    key_ids = [row["review_id"] for row in key]
    owner_ids = [row["review_id"] for row in owner]
    if len(set(blind_ids)) != expected_rows or blind_ids != key_ids or blind_ids != owner_ids:
        raise ValueError("Review IDs are duplicated, missing, or out of order")
    if any(a["pair_id"] != b["pair_id"] for a, b in zip(blind, key, strict=True)):
        raise ValueError("Blind and key pair IDs differ")

    class_counts: Counter[str] = Counter()
    flags_by_cell: dict[str, Counter[str]] = {}
    disagreement_ids = []
    uncertain_ids = []
    low_confidence_ids = []
    ambiguous_ids = []
    possible_overlap_ids = []
    incomplete_ids = []
    for source, review in zip(key, owner, strict=True):
        review_id = review["review_id"]
        stratum = source["stratum"]
        upstream = source["upstream_judgement"]
        if stratum not in {"person", "organization"} or upstream not in {
            "positive",
            "negative",
        }:
            raise ValueError(f"Invalid private key cell at {review_id}")
        cell = f"{stratum}:{upstream}"
        class_counts[cell] += 1
        flags = flags_by_cell.setdefault(cell, Counter())
        same = review["same_entity"].strip().lower()
        confidence = review["confidence"].strip().lower()
        ambiguous = review["name_only_ambiguous"].strip().lower()
        overlap = review["possible_atlas_overlap"].strip().lower()
        reason = review["reason"].strip()
        if (
            same not in {"yes", "no", "uncertain"}
            or confidence not in {"high", "low"}
            or ambiguous not in {"yes", "no"}
            or overlap not in {"yes", "no"}
            or not reason
        ):
            incomplete_ids.append(review_id)
            continue
        if same == "uncertain":
            uncertain_ids.append(review_id)
            flags["uncertain"] += 1
        elif (same == "yes") != (upstream == "positive"):
            disagreement_ids.append(review_id)
            flags["label_disagreement"] += 1
        if confidence == "low":
            low_confidence_ids.append(review_id)
            flags["low_confidence"] += 1
        if ambiguous == "yes":
            ambiguous_ids.append(review_id)
            flags["name_only_ambiguous"] += 1
        if overlap == "yes":
            possible_overlap_ids.append(review_id)
            flags["possible_atlas_overlap"] += 1
    if class_counts != expected_counts:
        raise ValueError(f"Review sample class counts changed: {dict(class_counts)}")
    if incomplete_ids:
        raise ValueError(
            f"{len(incomplete_ids)} review rows have missing or invalid fields; "
            f"first: {', '.join(incomplete_ids[:5])}"
        )
    return {
        "status": "review_complete_pending_adjudication_and_protocol_lock",
        "scope": "Score-blind label audit; no model scores or raw gated rows",
        "review_count": expected_rows,
        "class_counts": dict(sorted(class_counts.items())),
        "review_flags_by_cell": {
            cell: dict(sorted(flags.items())) for cell, flags in sorted(flags_by_cell.items())
        },
        "disagreement_ids": disagreement_ids,
        "uncertain_ids": uncertain_ids,
        "low_confidence_ids": low_confidence_ids,
        "name_only_ambiguous_ids": ambiguous_ids,
        "possible_atlas_overlap_ids": possible_overlap_ids,
    }


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUT}")
    manifest = json.loads(STAGE_MANIFEST.read_text())
    if (
        manifest["status"] != "stage1_score_blind_review_pending"
        or manifest["review_count"] != sum(STAGE_COUNTS.values())
        or manifest["counts_by_cell"] != STAGE_COUNTS
        or manifest["blind_draft_sha256"] != sha256(STAGE_BLIND)
        or manifest["private_key_sha256"] != sha256(STAGE_KEY)
        or manifest["input_sha256"]["full_review_manifest"] != sha256(FULL_MANIFEST)
        or manifest["input_sha256"]["candidate_selection"] != sha256(SELECTION)
    ):
        raise ValueError("Stage-one blind worksheet or private key differs from its manifest")
    blind = read_csv(STAGE_BLIND)
    key = read_csv(STAGE_KEY)
    owner = read_csv(STAGE_OWNER)
    if [row["review_id"] for row in blind] != manifest["stage1_review_ids"]:
        raise ValueError("Stage-one review IDs differ from the saved manifest")
    try:
        report = validate_rows(blind, key, owner, STAGE_COUNTS)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    report["input_sha256"] = {
        "stage1_manifest": sha256(STAGE_MANIFEST),
        "blind_worksheet": sha256(STAGE_BLIND),
        "private_key": sha256(STAGE_KEY),
        "owner_review": sha256(STAGE_OWNER),
    }
    report["script_sha256"] = sha256(Path(__file__))
    OUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved score-blind audit summary: {OUT}")


if __name__ == "__main__":
    main()

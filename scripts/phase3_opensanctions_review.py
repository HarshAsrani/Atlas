"""Create a local, label-blind review worksheet from selected external pairs.

The worksheet and key contain gated names/metadata and stay under ignored
`data/private/`. The public manifest records only counts and file hashes.
"""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from scripts.phase3_dev_router import sha256
from scripts.phase3_opensanctions_components import rows

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data/results"
SELECTION = RESULTS / "phase3_opensanctions_pairs_candidate_selection.json"
MANIFEST = RESULTS / "phase3_opensanctions_pairs_review_manifest.json"
PRIVATE = ROOT / "data/private"
BLIND = PRIVATE / "opensanctions_pairs_review_blind.csv"
KEY = PRIVATE / "opensanctions_pairs_review_key.csv"
OWNER = PRIVATE / "opensanctions_pairs_owner_review.csv"
SOURCE_SHA256 = "4044cf5f6edb0d2cdccf11326063f905408224c3b2fe261baa0d779d80a0edd1"
REVIEW_SEED = "atlas-phase3-opensanctions-score-blind-label-audit-v1"
REVIEW_TARGET = {"person": 200, "organization": 100}


def property_values(entity: dict, key: str) -> str:
    values = entity.get("properties", {}).get(key, [])
    return json.dumps(values, ensure_ascii=False) if isinstance(values, list) else "[]"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pairs", type=Path, required=True)
    args = parser.parse_args()
    for path in (BLIND, KEY, OWNER, MANIFEST):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite {path}")
    if sha256(args.pairs) != SOURCE_SHA256:
        raise ValueError("OpenSanctions Pairs archive differs from pinned v1 bytes")
    selection = json.loads(SELECTION.read_text())
    if (
        selection["status"] != "candidate_selection_pending_score_blind_review"
        or selection["source_sha256"] != SOURCE_SHA256
    ):
        raise ValueError("The candidate selection is not aligned")
    by_cell = {}
    for item in selection["selected_rows"]:
        by_cell.setdefault((item["stratum"], item["judgement"]), []).append(item)
    chosen = []
    for (stratum, _), items in sorted(by_cell.items()):
        ordered = sorted(
            items,
            key=lambda item: hashlib.sha256(
                f"{REVIEW_SEED}\0{item['pair_id']}".encode()
            ).hexdigest(),
        )
        chosen.extend(ordered[: REVIEW_TARGET[stratum]])
    chosen.sort(
        key=lambda item: hashlib.sha256(
            f"{REVIEW_SEED}\0blind\0{item['pair_id']}".encode()
        ).hexdigest()
    )
    by_number = {item["row_number"]: item for item in chosen}
    if len(by_number) != len(chosen):
        raise ValueError("Duplicate selected source row")
    source_rows = {number: row for number, row in rows(args.pairs) if number in by_number}
    if set(source_rows) != set(by_number):
        raise ValueError("Review source rows are missing")

    PRIVATE.mkdir(parents=True, exist_ok=True)
    blind_fields = [
        "review_id",
        "pair_id",
        "left_caption",
        "right_caption",
        "left_schema",
        "right_schema",
        "left_id",
        "right_id",
        "left_aliases",
        "right_aliases",
        "left_birth_dates",
        "right_birth_dates",
        "left_countries",
        "right_countries",
        "left_nationalities",
        "right_nationalities",
        "left_id_numbers",
        "right_id_numbers",
        "left_datasets",
        "right_datasets",
    ]
    key_fields = ["review_id", "pair_id", "stratum", "upstream_judgement"]
    owner_fields = [
        "review_id",
        "same_entity",
        "confidence",
        "name_only_ambiguous",
        "possible_atlas_overlap",
        "reason",
    ]
    with (
        BLIND.open("w", newline="") as blind_file,
        KEY.open("w", newline="") as key_file,
        OWNER.open("w", newline="") as owner_file,
    ):
        blind_writer = csv.DictWriter(blind_file, fieldnames=blind_fields, lineterminator="\n")
        key_writer = csv.DictWriter(key_file, fieldnames=key_fields, lineterminator="\n")
        owner_writer = csv.DictWriter(owner_file, fieldnames=owner_fields, lineterminator="\n")
        blind_writer.writeheader()
        key_writer.writeheader()
        owner_writer.writeheader()
        for index, item in enumerate(chosen, 1):
            source = source_rows[item["row_number"]]
            left, right = source["left"], source["right"]
            review_id = f"OSR{index:04d}"
            blind_writer.writerow(
                {
                    "review_id": review_id,
                    "pair_id": item["pair_id"],
                    "left_caption": left["caption"],
                    "right_caption": right["caption"],
                    "left_schema": left["schema"],
                    "right_schema": right["schema"],
                    "left_id": left["id"],
                    "right_id": right["id"],
                    "left_aliases": property_values(left, "alias"),
                    "right_aliases": property_values(right, "alias"),
                    "left_birth_dates": property_values(left, "birthDate"),
                    "right_birth_dates": property_values(right, "birthDate"),
                    "left_countries": property_values(left, "country"),
                    "right_countries": property_values(right, "country"),
                    "left_nationalities": property_values(left, "nationality"),
                    "right_nationalities": property_values(right, "nationality"),
                    "left_id_numbers": property_values(left, "idNumber"),
                    "right_id_numbers": property_values(right, "idNumber"),
                    "left_datasets": json.dumps(left.get("datasets", [])),
                    "right_datasets": json.dumps(right.get("datasets", [])),
                }
            )
            key_writer.writerow(
                {
                    "review_id": review_id,
                    "pair_id": item["pair_id"],
                    "stratum": item["stratum"],
                    "upstream_judgement": source["judgement"],
                }
            )
            owner_writer.writerow({"review_id": review_id})
    counts = Counter((item["stratum"], item["judgement"]) for item in chosen)
    manifest = {
        "status": "pending_score_blind_label_review",
        "scope": "Private gated worksheet and key; no model scores or raw names in this manifest",
        "review_seed": REVIEW_SEED,
        "review_count": len(chosen),
        "review_counts_by_cell": {str(key): count for key, count in sorted(counts.items())},
        "input_sha256": {
            "pairs_json_gz": SOURCE_SHA256,
            "candidate_selection": sha256(SELECTION),
        },
        "blind_draft_sha256": sha256(BLIND),
        "private_key_sha256": sha256(KEY),
        "owner_draft_sha256": sha256(OWNER),
        "script_sha256": sha256(Path(__file__)),
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(f"Saved private review worksheet and manifest: {len(chosen)} rows")


if __name__ == "__main__":
    main()

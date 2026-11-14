"""Pre-score source and exact-name overlap screen for pinned OpenSanctions Pairs v1."""

import argparse
import csv
import gzip
import json
from collections import Counter
from pathlib import Path

from scripts.phase3_dev_router import sha256

from atlas.seeds import load_seeds, norm_key

ROOT = Path(__file__).resolve().parents[1]
XML = ROOT / "data/raw/treasury/sdn_enhanced.xml"
SPLIT = ROOT / "data/splits/split_v1.csv"
OUT = ROOT / "data/results/phase3_opensanctions_pairs_screen.json"
REVISION = "836dd9d1f0d91f479f275765ac428cca0a6f19cb"


def name_values(entity: dict) -> list[str]:
    values = [entity["caption"]]
    for key, names in entity.get("properties", {}).items():
        if key.casefold() == "name" or "alias" in key.casefold():
            if isinstance(names, list):
                values.extend(value for value in names if isinstance(value, str))
    return values


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pairs", type=Path, required=True, help="Pinned gated pairs.json.gz")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(f"Refusing to overwrite {args.out}")
    if not args.pairs.is_file():
        raise FileNotFoundError(args.pairs)

    seeds = load_seeds(str(XML))
    with SPLIT.open(newline="") as source:
        splits = {f"ofac-{row['id']}": row["split"] for row in csv.DictReader(source)}
    atlas_ids = {f"ofac-{seed['id']}" for seed in seeds}
    if atlas_ids != splits.keys():
        raise ValueError("Atlas XML entities and train/dev/test split IDs differ")
    atlas_names = {
        norm_key(name)
        for seed in seeds
        for name in (
            seed["name"],
            *seed["aliases"],
            *seed["weak_aliases"],
            *seed["native_names"],
        )
    } - {""}
    counts = Counter()
    schemas = Counter()
    survivor_schemas = Counter()
    survivor_dataset_presence = Counter()
    organization_schemas = {"Company", "Organization", "LegalEntity", "PublicBody"}
    line_number = 0
    with gzip.open(args.pairs, "rt") as source:
        for line_number, line in enumerate(source, 1):
            row = json.loads(line)
            label = row["judgement"]
            if label not in ("positive", "negative"):
                raise ValueError(f"Unexpected judgement on row {line_number}")
            left, right = row["left"], row["right"]
            if not all(
                isinstance(entity.get("id"), str)
                and isinstance(entity.get("caption"), str)
                and isinstance(entity.get("referents"), list)
                for entity in (left, right)
            ):
                raise ValueError(f"Unexpected entity schema on row {line_number}")
            ids = {
                value
                for entity in (left, right)
                for value in (entity["id"], *entity["referents"])
                if isinstance(value, str)
            }
            direct_atlas_id = bool(ids & atlas_ids)
            for split in {splits[value] for value in ids & atlas_ids}:
                counts[f"direct_atlas_id_{split}_{label}"] += 1
            ofac_source = any(value.casefold().startswith("ofac-") for value in ids) or any(
                "us_ofac_sdn" in entity.get("datasets", ()) for entity in (left, right)
            )
            exact_atlas_name = any(
                norm_key(name) in atlas_names
                for entity in (left, right)
                for name in name_values(entity)
            )
            counts[f"total_{label}"] += 1
            schemas[f"{left['schema']}:{right['schema']}:{label}"] += 1
            for reason, hit in (
                ("direct_atlas_id", direct_atlas_id),
                ("any_ofac_source", ofac_source),
                ("exact_atlas_name", exact_atlas_name),
            ):
                if hit:
                    counts[f"{reason}_{label}"] += 1
            if not (ofac_source or exact_atlas_name):
                counts[f"survive_conservative_exact_screen_{label}"] += 1
                survivor_schemas[f"{left['schema']}:{right['schema']}:{label}"] += 1
                if left["schema"] == right["schema"] == "Person":
                    stratum = "person"
                elif (
                    left["schema"] in organization_schemas
                    and right["schema"] in organization_schemas
                ):
                    stratum = "organization"
                else:
                    stratum = None
                if stratum:
                    for dataset in set(left.get("datasets", ())) | set(right.get("datasets", ())):
                        survivor_dataset_presence[f"{stratum}:{label}:{dataset}"] += 1

    report = {
        "scope": "Pre-score source and exact-name screen only; fuzzy/entity overlap remains open",
        "dataset": "sanctions-er-anon/opensanctions_pairs",
        "dataset_revision": REVISION,
        "input_sha256": {
            "pairs_json_gz": sha256(args.pairs),
            "atlas_xml": sha256(XML),
            "atlas_split": sha256(SPLIT),
        },
        "script_sha256": sha256(Path(__file__)),
        "atlas_entity_count": len(seeds),
        "atlas_normalized_name_count": len(atlas_names),
        "counts": dict(sorted(counts.items())),
        "schema_counts": dict(sorted(schemas.items())),
        "survivor_schema_counts": dict(sorted(survivor_schemas.items())),
        "survivor_dataset_presence": dict(sorted(survivor_dataset_presence.items())),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {args.out}: {line_number} pairs")


if __name__ == "__main__":
    main()

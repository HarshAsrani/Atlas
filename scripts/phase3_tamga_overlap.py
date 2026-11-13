"""Reproducible exact-name and source-ID overlap screen for Tamga v1.0.

This reads labels and names only; it does not run or choose a model. It is a
preliminary exclusion audit, not proof that the remaining rows are independent.
"""

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from atlas.seeds import load_seeds, norm_key

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pairs", type=Path, required=True, help="Pinned Tamga v1.0 JSONL")
    parser.add_argument("--out", type=Path, default=ROOT / "data/results/phase3_tamga_overlap.json")
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(f"Refusing to overwrite {args.out}")
    xml = ROOT / "data/raw/treasury/sdn_enhanced.xml"
    split_path = ROOT / "data/splits/split_v1.csv"
    with split_path.open(newline="") as source:
        splits = {row["id"]: row["split"] for row in csv.DictReader(source)}
    names = defaultdict(set)
    for seed in load_seeds(str(xml)):
        split = splits.get(seed["id"])
        if split is None:
            raise ValueError(f"OFAC entity {seed['id']} has no Atlas split")
        for name in (seed["name"], *seed["aliases"], *seed["weak_aliases"]):
            names[norm_key(name)].add(split)
    counts = Counter()
    retained = []
    overlap = []
    with args.pairs.open() as source:
        for line in source:
            row = json.loads(line)
            source_id = row["source"].split(":", 1)[1].split("#", 1)[0]
            ofac_source = row["source"].startswith("ofac-sdn:")
            source_split = splits.get(source_id) if ofac_source else None
            hit_splits = set(names.get(norm_key(row["name_a"]), ()))
            hit_splits.update(names.get(norm_key(row["name_b"]), ()))
            label = "positive" if row["same_entity"] else "negative"
            counts[f"total_{label}"] += 1
            counts[f"source_{row['source'].split(':', 1)[0]}_{label}"] += 1
            if ofac_source or hit_splits:
                counts[f"excluded_{label}"] += 1
                overlap.append(
                    {
                        "id": row["id"],
                        "ofac_source": ofac_source,
                        "source_split": source_split,
                        "exact_name_splits": sorted(hit_splits),
                    }
                )
            else:
                counts[f"retained_{label}"] += 1
                retained.append(row["id"])
    report = {
        "scope": "Exact-name/source-ID pre-score audit only; fuzzy/entity crosswalk remains open",
        "tamga_revision": "36d4c1f2e588857ce16ebd7ca4295dd72b5fd99f",
        "input_sha256": {
            "tamga_pairs": sha256(args.pairs),
            "atlas_xml": sha256(xml),
            "atlas_split": sha256(split_path),
        },
        "script_sha256": sha256(Path(__file__)),
        "counts": dict(sorted(counts.items())),
        "excluded_rows": overlap,
        "retained_ids": retained,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {args.out}: {len(retained)} retained, {len(overlap)} excluded")


if __name__ == "__main__":
    main()

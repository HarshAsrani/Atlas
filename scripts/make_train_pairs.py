"""Build the encoder's training triplets from TRAIN entities (baseline 1; D-009, D-016).

Run:  python scripts/make_train_pairs.py [--seed 0] [--clean-per-seed 2] [--attacked-per-seed 1]
Writes data/train/encoder_triplets.csv (anchor, positive, negative, entity_id, source) and
encoder_triplets_manifest.json (counts, SHA-256 of XML, split file, code and output). Same
seed, XML and split give a byte-identical file. Dev and test entities are never used.
"""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from atlas.seeds import DEFAULT_XML, load_seeds, name_index
from atlas.trainpairs import build_triplets

p = argparse.ArgumentParser()
p.add_argument("--seed", type=int, default=0)
p.add_argument("--clean-per-seed", type=int, default=2)
p.add_argument("--attacked-per-seed", type=int, default=1)
p.add_argument("--xml", default=DEFAULT_XML)
p.add_argument("--split-file", default="data/splits/split_v1.csv")
p.add_argument("--out-dir", default="data/train")
args = p.parse_args()


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


seeds = load_seeds(args.xml)
with open(args.split_file, newline="") as f:
    split = {r["id"]: r["split"] for r in csv.DictReader(f)}
train = [s for s in seeds if split[s["id"]] == "train"]
rows = build_triplets(
    train, name_index(seeds), args.seed, args.clean_per_seed, args.attacked_per_seed
)

out = Path(args.out_dir)
out.mkdir(parents=True, exist_ok=True)
path = out / "encoder_triplets.csv"
with open(path, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
manifest = {
    "seed": args.seed,
    "train_entities": len(train),
    "triplets": len(rows),
    "entities_with_a_triplet": len({r["entity_id"] for r in rows}),
    "by_source": dict(sorted(Counter(r["source"] for r in rows).items())),
    "xml_sha256": sha(args.xml),
    "split_sha256": sha(args.split_file),
    "code_sha256": {
        m: sha(f"src/atlas/{m}.py") for m in ["trainpairs", "attacks", "perturb", "split"]
    },
    "output_sha256": sha(path),
}
(out / "encoder_triplets_manifest.json").write_text(
    json.dumps(manifest, indent=2, sort_keys=True) + "\n"
)
print(json.dumps({k: v for k, v in manifest.items() if not k.endswith("sha256")}, indent=2))

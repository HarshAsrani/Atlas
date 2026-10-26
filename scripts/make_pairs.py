"""Write dev pairs and a manifest (seed, counts, code and data hashes).

Run:  python scripts/make_pairs.py --n 200 --seed 0
      -> data/pairs/dev_n200_seed0.jsonl and dev_n200_seed0.manifest.json
Same seed, n and XML always give a byte-identical file.
"""

import argparse
import csv
import hashlib
import json
import os
from collections import Counter

from atlas.pairs import build_pairs, file_sha256
from atlas.seeds import DEFAULT_XML, load_seeds

p = argparse.ArgumentParser()
p.add_argument("--n", type=int, default=200)
p.add_argument("--seed", type=int, default=0)
p.add_argument("--xml", default=DEFAULT_XML)
p.add_argument("--split", default="data/splits/split_v1.csv")
p.add_argument("--out-dir", default="data/pairs")
args = p.parse_args()

seeds = load_seeds(args.xml)
with open(args.split, newline="") as f:
    split = {row["id"]: row["split"] for row in csv.DictReader(f)}
dev = [s for s in seeds if split.get(s["id"]) == "dev"]
pairs = build_pairs(dev, args.seed, args.n)

stem = f"dev_n{args.n}_seed{args.seed}"
os.makedirs(args.out_dir, exist_ok=True)
out = os.path.join(args.out_dir, f"{stem}.jsonl")
with open(out, "w", encoding="utf-8") as f:
    for row in pairs:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

code_sha = hashlib.sha256(
    b"".join(open(f"src/atlas/{m}.py", "rb").read() for m in ("pairs", "perturb", "seeds"))
).hexdigest()
manifest = {
    "seed": args.seed,
    "n_requested": args.n,
    "n_written": len(pairs),
    "split": "dev",
    "dev_entities": len(dev),
    "counts_by_set_label": {
        f"{k[0]}/label{k[1]}": v for k, v in Counter((r["set"], r["label"]) for r in pairs).items()
    },
    "counts_by_category": dict(Counter(r["category"] for r in pairs)),
    "collision_pairs": sum(r["collision"] for r in pairs),
    "xml_sha256": file_sha256(args.xml),
    "split_sha256": file_sha256(args.split),
    "code_sha256": code_sha,
    "pairs_sha256": file_sha256(out),
}
with open(os.path.join(args.out_dir, f"{stem}.manifest.json"), "w") as f:
    json.dump(manifest, f, indent=2)
    f.write("\n")
print(json.dumps(manifest, indent=2))

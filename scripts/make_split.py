"""Write the entity-level split (D-007) to data/splits/split_v1.csv (id and split only).

Run:  python scripts/make_split.py [--seed 0] [--xml PATH] [--out PATH]
Prints counts and SHA-256 hashes of the input XML and the output file; copy them to data/README.md.
"""

import argparse
import csv
import hashlib
from collections import Counter

from atlas.seeds import DEFAULT_XML, load_seeds
from atlas.split import assign_splits, clusters

p = argparse.ArgumentParser()
p.add_argument("--seed", type=int, default=0)
p.add_argument("--xml", default=DEFAULT_XML)
p.add_argument("--out", default="data/splits/split_v1.csv")
args = p.parse_args()

seeds = load_seeds(args.xml)
split = assign_splits(seeds, args.seed)
sizes = Counter(clusters(seeds).values())

with open(args.out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "split"])
    for s in seeds:  # seeds are sorted by id, so the file is too
        w.writerow([s["id"], split[s["id"]]])

counts = Counter(split.values())
print(f"seed={args.seed}  entities={len(seeds)}  clusters={len(sizes)}")
multi = [n for n in sizes.values() if n > 1]
print(
    f"clusters with >1 entity: {len(multi)}  entities in them: {sum(multi)}  "
    f"largest: {max(sizes.values())}"
)
for name in ("train", "dev", "test"):
    print(f"  {name:5} {counts[name]:6}  {counts[name] / len(seeds):.1%}")
print(f"xml sha256: {hashlib.sha256(open(args.xml, 'rb').read()).hexdigest()}")
print(f"split sha256: {hashlib.sha256(open(args.out, 'rb').read()).hexdigest()}  ({args.out})")

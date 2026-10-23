"""Build the dev recall set and negatives panel (D-007), plus a manifest with hashes.

Run:  python scripts/make_pairs.py [--seed 0] [--recall 200] [--panel 1000] [--tag dev_proto]
Writes data/pairs/<tag>_recall.csv, <tag>_panel.csv and <tag>_manifest.json. Dev seeds only: the
test set is built once, later, on purpose. Same seed, XML and split give byte-identical files.
Full size (Gate 2): --recall 700 --panel 3000 --tag dev.
"""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from atlas.pairs import build_panel, build_recall
from atlas.seeds import DEFAULT_XML, load_seeds, name_index

SRC = ["seeds", "perturb", "split", "pairs"]  # code that decides the output

p = argparse.ArgumentParser()
p.add_argument("--seed", type=int, default=0)
p.add_argument("--recall", type=int, default=200)
p.add_argument("--panel", type=int, default=1000)
p.add_argument("--tag", default="dev_proto")
p.add_argument("--xml", default=DEFAULT_XML)
p.add_argument("--split-file", default="data/splits/split_v1.csv")
p.add_argument("--out-dir", default="data/pairs")
args = p.parse_args()


def sha(path: str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


seeds = load_seeds(args.xml)
with open(args.split_file, newline="") as f:
    split = {r["id"]: r["split"] for r in csv.DictReader(f)}
dev = [s for s in seeds if split[s["id"]] == "dev"]
index = name_index(seeds)  # collisions are checked against the whole list

recall = build_recall(dev, index, args.seed, args.recall)
panel = build_panel(dev, index, args.seed, args.panel)

out = Path(args.out_dir)
out.mkdir(parents=True, exist_ok=True)
files = {}
for name, rows in (("recall", recall), ("panel", panel)):
    path = out / f"{args.tag}_{name}.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    files[path.name] = sha(path)

manifest = {
    "seed": args.seed,
    "split": "dev",
    "requested": {"recall": args.recall, "panel": args.panel},
    "dev_entities": len(dev),
    "recall_by_category": dict(Counter(r["category"] for r in recall)),
    "recall_collisions": sum(r["collision"] for r in recall),
    "panel_by_kind": dict(Counter(r["kind"] for r in panel)),
    "panel_collisions": sum(r["collision"] for r in panel),
    "xml_sha256": sha(args.xml),
    "split_sha256": sha(args.split_file),
    "code_sha256": {m: sha(f"src/atlas/{m}.py") for m in SRC},
    "output_sha256": files,
}
mpath = out / f"{args.tag}_manifest.json"
mpath.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
print(json.dumps({k: v for k, v in manifest.items() if not k.endswith("sha256")}, indent=2))
print(f"wrote {len(recall)} pairs, {len(panel)} panel names -> {out}/{args.tag}_*")

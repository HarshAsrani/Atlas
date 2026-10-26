"""Build one split's recall set, negatives panel, weak-alias set and ambiguous set (D-007, D-016).

Run:  python scripts/make_pairs.py [--split dev|test] [--seed 0] [--recall 200] [--panel 1000]
                                   [--weak 100] [--tag dev_proto]
Writes data/pairs/<tag>_recall.csv, _panel.csv, _weak.csv, _ambiguous.csv and _manifest.json.
Same seed, XML and split give byte-identical files. Full size (Gate 2):
    python scripts/make_pairs.py --split dev  --recall 700 --panel 3000 --tag dev
    python scripts/make_pairs.py --split test --recall 700 --panel 3000 --tag test
The test set is BUILT ONCE (and scored once): this script refuses to overwrite it.
Invariants (the script stops if one breaks): no query appears twice in the recall set, and no
panel name equals a recall query.
"""

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from atlas.pairs import build_panel, build_recall, build_weak, edge_counts, near_duplicates
from atlas.seeds import DEFAULT_XML, load_seeds, name_index, norm_key

SRC = ["seeds", "perturb", "split", "pairs"]  # code that decides the output

p = argparse.ArgumentParser()
p.add_argument("--split", choices=["dev", "test"], default="dev")
p.add_argument("--seed", type=int, default=0)
p.add_argument("--recall", type=int, default=200)
p.add_argument("--panel", type=int, default=1000)
p.add_argument("--weak", type=int, default=100)
p.add_argument("--tag", default="dev_proto")
p.add_argument("--xml", default=DEFAULT_XML)
p.add_argument("--split-file", default="data/splits/split_v1.csv")
p.add_argument("--out-dir", default="data/pairs")
args = p.parse_args()

out = Path(args.out_dir)
NAMES = ["recall", "panel", "weak", "ambiguous"]
if args.split == "test" and any((out / f"{args.tag}_{n}.csv").exists() for n in NAMES):
    sys.exit(f"{args.tag}: the test set already exists. It is built once (D-007); not overwriting.")


def sha(path: str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


seeds = load_seeds(args.xml)
with open(args.split_file, newline="") as f:
    split = {r["id"]: r["split"] for r in csv.DictReader(f)}
part = [s for s in seeds if split[s["id"]] == args.split]
index = name_index(seeds)  # collisions are checked against the whole list

recall = build_recall(part, index, args.seed, args.recall)
recall_keys = frozenset(norm_key(r["query"]) for r in recall)
panel = build_panel(part, index, args.seed, args.panel, avoid=recall_keys)
weak = build_weak(part, index, args.seed, args.weak)

# Invariants: a string is never two pairs, nor both a positive and a negative.
assert len(recall_keys) == len(recall), "duplicate query in the recall set"
assert not recall_keys & {norm_key(r["query"]) for r in panel}, "panel name equals a recall query"

ambiguous = [
    {
        "source": src,
        "id": r.get("pair_id") or r["name_id"],
        "kind": r.get("category") or r["kind"],
        "query": r["query"],
        "list_name_or_target": r.get("list_name") or r["target_id"],
        "collision_ids": r["collision_ids"],
    }
    for src, rows in (("recall", recall), ("panel", panel), ("weak", weak))
    for r in rows
    if r["collision"]
]
AMBIGUOUS_FIELDS = ["source", "id", "kind", "query", "list_name_or_target", "collision_ids"]

out.mkdir(parents=True, exist_ok=True)
files = {}
for name, rows in zip(NAMES, (recall, panel, weak, ambiguous), strict=True):
    path = out / f"{args.tag}_{name}.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else AMBIGUOUS_FIELDS)
        w.writeheader()
        w.writerows(rows)
    files[path.name] = sha(path)

manifest = {
    "seed": args.seed,
    "split": args.split,
    "requested": {"recall": args.recall, "panel": args.panel, "weak": args.weak},
    "split_entities": len(part),
    "recall_by_category": dict(Counter(r["category"] for r in recall)),
    "panel_by_kind": dict(Counter(r["kind"] for r in panel)),
    "weak_pairs": len(weak),
    "collisions": {
        "recall": sum(r["collision"] for r in recall),
        "panel": sum(r["collision"] for r in panel),
        "weak": sum(r["collision"] for r in weak),
    },
    "edge_cases_recall": edge_counts(recall),
    "near_duplicates_recall_jw97": near_duplicates(recall),
    "xml_sha256": sha(args.xml),
    "split_sha256": sha(args.split_file),
    "code_sha256": {m: sha(f"src/atlas/{m}.py") for m in SRC},
    "output_sha256": files,
}
mpath = out / f"{args.tag}_manifest.json"
mpath.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
print(json.dumps({k: v for k, v in manifest.items() if not k.endswith("sha256")}, indent=2))
print(
    f"wrote {len(recall)} pairs, {len(panel)} panel names, {len(weak)} weak -> {out}/{args.tag}_*"
)

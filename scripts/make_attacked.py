"""Apply the 12 attacks to a recall set: every (pair, attack) that applies becomes one row.

Run:  python scripts/make_attacked.py [--tag dev] [--seed 0]
Reads data/pairs/<tag>_recall.csv, writes <tag>_attacked.csv and <tag>_attacked_manifest.json
(per-attack coverage, SHA-256 of the input, the attack code and the output). The negatives panel
is NOT attacked: the false-positive threshold is set on clean names (D-016). Same seed, same files.
The attacked TEST set is built once, like the test set itself.
"""

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from atlas.attacks import ATTACKS, HELD_OUT
from atlas.seeds import rng_for

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev")
p.add_argument("--seed", type=int, default=0)
p.add_argument("--pairs-dir", default="data/pairs")
args = p.parse_args()

d = Path(args.pairs_dir)
src, out = d / f"{args.tag}_recall.csv", d / f"{args.tag}_attacked.csv"
if args.tag == "test" and out.exists():
    sys.exit(f"{out} exists. The attacked test set is built once; not overwriting.")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


with open(src, newline="") as f:
    recall = list(csv.DictReader(f))

rows = []
for r in recall:
    for name, fn in ATTACKS.items():
        res = fn(r["query"], rng_for(args.seed, f"{r['pair_id']}|{name}", "attack"))
        if res:
            rows.append(
                {
                    "attacked_id": f"A{len(rows):05d}",
                    "pair_id": r["pair_id"],
                    "attack": name,
                    "query_attacked": res[0],
                    "query_clean": r["query"],
                    "detail": res[1],
                    "category": r["category"],
                    "seed_id": r["seed_id"],
                    "schema": r["schema"],
                    "list_name": r["list_name"],
                    "label": r["label"],
                    "collision": r["collision"],
                }
            )
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

cover = Counter(r["attack"] for r in rows)
manifest = {
    "seed": args.seed,
    "pairs": len(recall),
    "attacked_rows": len(rows),
    "applicable_pairs_per_attack": {n: cover[n] for n in ATTACKS},
    "held_out_attacks": list(HELD_OUT),
    "input_sha256": sha(src),
    "attacks_code_sha256": sha(Path("src/atlas/attacks.py")),
    "output_sha256": sha(out),
}
(d / f"{args.tag}_attacked_manifest.json").write_text(
    json.dumps(manifest, indent=2, sort_keys=True) + "\n"
)
print(f"{len(recall)} pairs -> {len(rows)} attacked rows ({args.tag})")
for n in ATTACKS:
    held = " (held out of training)" if n in HELD_OUT else ""
    print(f"  {n:18} applies to {cover[n]:4} / {len(recall)}{held}")

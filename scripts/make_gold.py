"""Write the 50-pair gold slice for the owner to label (D-007). Labels are left blank.

Run:  python scripts/make_gold.py [--seed 0]
Reads the built TEST set (data/pairs/test_*.csv), writes data/gold/gold_slice.csv with columns
gold_id, query, list_name, owner_label, owner_note. The generator's category and label are NOT
written; scripts/gold_report.py rebuilds them from the same seed. Refuses to overwrite a slice.
"""

import argparse
import csv
import sys
from pathlib import Path

from rapidfuzz import process
from rapidfuzz.distance import JaroWinkler

from atlas.gold import build_gold
from atlas.seeds import DEFAULT_XML, load_seeds, norm_key

p = argparse.ArgumentParser()
p.add_argument("--seed", type=int, default=0)
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--out", default="data/gold/gold_slice.csv")
p.add_argument("--xml", default=DEFAULT_XML)
args = p.parse_args()

out = Path(args.out)
if out.exists():
    sys.exit(f"{out} exists. The gold slice is labelled once; not overwriting.")


def rows(name: str) -> list[dict]:
    with open(Path(args.pairs_dir) / f"test_{name}.csv", newline="") as f:
        return list(csv.DictReader(f))


seeds = load_seeds(args.xml)
name_of = {s["id"]: s["name"] for s in seeds}
by_key = {norm_key(s["name"]): s["name"] for s in seeds}
keys = list(by_key)


def list_name_of(r: dict) -> str:
    if r["target_id"]:
        return name_of[r["target_id"]]
    return by_key[process.extractOne(norm_key(r["query"]), keys, scorer=JaroWinkler.similarity)[0]]


blank, _ = build_gold(rows("recall"), rows("panel"), list_name_of, args.seed)
out.parent.mkdir(parents=True, exist_ok=True)
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(blank[0]))
    w.writeheader()
    w.writerows(blank)
print(f"wrote {len(blank)} pairs to {out}: fill owner_label with same / different / unsure")

"""Compare the owner's gold labels with the generator's labels (label noise; D-007).

Run:  python scripts/gold_report.py [--seed 0] [--gold data/gold/gold_slice.csv]
Diagnostic only: the slice is never used for tuning or selection. Pairs the owner marked
"unsure" (or left blank) are counted but left out of agreement. Needs the labelled slice.
"""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

from rapidfuzz import process
from rapidfuzz.distance import JaroWinkler

from atlas.gold import LABELS, build_gold
from atlas.seeds import DEFAULT_XML, load_seeds, norm_key
from atlas.stats import wilson

p = argparse.ArgumentParser()
p.add_argument("--seed", type=int, default=0)
p.add_argument("--gold", default="data/gold/gold_slice.csv")
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--xml", default=DEFAULT_XML)
args = p.parse_args()


def rows(path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


seeds = load_seeds(args.xml)
name_of = {s["id"]: s["name"] for s in seeds}
by_key = {norm_key(s["name"]): s["name"] for s in seeds}
keys = list(by_key)


def list_name_of(r: dict) -> str:
    if r["target_id"]:
        return name_of[r["target_id"]]
    return by_key[process.extractOne(norm_key(r["query"]), keys, scorer=JaroWinkler.similarity)[0]]


pairs = Path(args.pairs_dir)
_, key = build_gold(
    rows(pairs / "test_recall.csv"), rows(pairs / "test_panel.csv"), list_name_of, args.seed
)
key = {k["gold_id"]: k for k in key}
agree, total, unsure = defaultdict(int), defaultdict(int), defaultdict(int)
for r in rows(args.gold):
    k = key[r["gold_id"]]
    label = LABELS.get(r["owner_label"].strip().lower())
    if label is None:
        unsure[k["group"]] += 1
        continue
    total[k["group"]] += 1
    agree[k["group"]] += label == int(k["generator_label"])
    if label != int(k["generator_label"]):
        print(
            f"DISAGREE {r['gold_id']} [{k['group']}] {r['query']!r} vs {r['list_name']!r}: "
            f"owner {r['owner_label']}, generator {k['generator_label']}  {r['owner_note']}"
        )
print(f"{'group':18} {'agree':>7} {'of':>4} {'unsure':>7}  95% Wilson interval for agreement")
for g in sorted(total.keys() | unsure.keys()):
    lo, hi = wilson(agree[g], total[g])
    print(f"{g:18} {agree[g]:7} {total[g]:4} {unsure[g]:7}  {lo:.2f} - {hi:.2f}")
a, t = sum(agree.values()), sum(total.values())
lo, hi = wilson(a, t)
print(f"{'ALL':18} {a:7} {t:4} {sum(unsure.values()):7}  {lo:.2f} - {hi:.2f}")

"""Audit the seed list: duplicates, odd names, entities with no aliases, per-split counts.

Run:  python scripts/seed_audit.py [--xml PATH] [--split data/splits/split_v1.csv] [--examples 8]
Read-only. Record the printed numbers in data/README.md.
"""

import argparse
import csv
import re
from collections import Counter, defaultdict

from atlas.perturb import is_latin
from atlas.seeds import DEFAULT_XML, load_seeds

p = argparse.ArgumentParser()
p.add_argument("--xml", default=DEFAULT_XML)
p.add_argument("--split", default="data/splits/split_v1.csv")
p.add_argument("--examples", type=int, default=8)
args = p.parse_args()

seeds = load_seeds(args.xml)
n = args.examples
print(f"seeds: {len(seeds)}  by schema: {dict(Counter(s['schema'] for s in seeds))}")

ids = Counter(s["id"] for s in seeds)
print(f"\nduplicate ids: {sum(1 for c in ids.values() if c > 1)}")

by_name = defaultdict(list)
for s in seeds:
    by_name[s["name"].casefold()].append(s["id"])
shared = {k: v for k, v in by_name.items() if len(v) > 1}
print(f"primary names shared by 2+ entities (collisions, kept and flagged): {len(shared)}")
for name, sids in list(shared.items())[:n]:
    print(f"  {name!r}: ids {', '.join(sids)}")

print("\nodd names:")
odd = {
    "under 3 characters": lambda s: len(s["name"].strip()) < 3,
    "no letters": lambda s: not re.search(r"[^\W\d_]", s["name"]),
    "contains a digit": lambda s: re.search(r"\d", s["name"]),
    "contains a comma": lambda s: "," in s["name"],
    "leading or trailing punctuation": lambda s: (
        re.match(r"\W", s["name"]) or re.search(r"\W$", s["name"])
    ),
    "double space or tab": lambda s: re.search(r"\s{2,}|\t", s["name"]),
}
for label, test in odd.items():
    hits = [s["name"] for s in seeds if test(s)]
    print(f"  {label}: {len(hits)}" + (f"  e.g. {hits[:3]}" if hits else ""))

no_alias = [s for s in seeds if not s["aliases"] and not s["weak_aliases"]]
print(f"\nentities with no aliases at all: {len(no_alias)} ({len(no_alias) / len(seeds):.1%})")
print(f"entities with no name_parts: {sum(1 for s in seeds if not s['name_parts'])}")

try:
    with open(args.split, newline="") as f:
        split = {row["id"]: row["split"] for row in csv.DictReader(f)}
except FileNotFoundError:
    print(f"\nno split file at {args.split}; skipping per-split counts")
else:
    print(f"\nper split ({args.split}):")
    for name in ("train", "dev", "test"):
        ids_in = [s for s in seeds if split.get(s["id"]) == name]
        native = sum(1 for s in ids_in if any(not is_latin(a) for a in s["aliases"]))
        weak = sum(1 for s in ids_in if s["weak_aliases"])
        print(
            f"  {name:5} entities {len(ids_in):6}  with native-script alias {native}  "
            f"with weak alias {weak}"
        )
    unmatched = len(seeds) - sum(1 for s in seeds if s["id"] in split)
    print(f"  seeds missing from the split file: {unmatched}")

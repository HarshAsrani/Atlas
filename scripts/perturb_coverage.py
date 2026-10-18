"""Report how many seed entries can produce each perturbation category, with examples.

Run:  python scripts/perturb_coverage.py [--seed 0] [--csv PATH]  (default: the OpenSanctions CSV)
Same --seed and same CSV always print identical output (see seeds.rng_for).
"""

import argparse
import random

from atlas.perturb import CATEGORIES
from atlas.seeds import load_seeds, rng_for

p = argparse.ArgumentParser()
p.add_argument("--seed", type=int, default=0)
p.add_argument("--csv", default="data/raw/opensanctions/targets.simple.csv")
p.add_argument("--examples", type=int, default=6)
args = p.parse_args()

seeds = load_seeds(args.csv)
print(f"{len(seeds)} seeds loaded from {args.csv} (seed={args.seed})")
for cat, fn in CATEGORIES.items():
    hits = []
    for s in seeds:
        out = fn(s, rng_for(args.seed, s["id"], cat))
        if out:
            hits.append((s["name"], *out))
    print(f"\n== {cat}: {len(hits)} / {len(seeds)} entries qualify")
    # Examples are sampled with their own fixed generator so the printout is repeatable.
    for name, query, detail in random.Random(args.seed).sample(hits, min(args.examples, len(hits))):
        print(f"  {name!r} -> {query!r}   [{detail}]")

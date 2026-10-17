"""Load seed entries (the "list side" of every eval pair) from the OpenSanctions CSV.

Reproducibility rules used across the eval-set code:
  * Seeds are returned sorted by id, so file row order never matters.
  * Randomness is never global. Each (entry, category) gets its own generator from
    `rng_for`, so adding or removing one entry/category cannot shift the others' results.
"""

import csv
import random

# Vessels, wallets, aircraft etc. are not names a person/org screening system matches on.
KEEP_SCHEMAS = {"Person", "Organization"}


def load_seeds(path: str) -> list[dict]:
    """Return [{"id", "name", "schema", "aliases": [str, ...]}], sorted by id.

    Input: OpenSanctions `targets.simple.csv` (aliases are ';'-separated in one column).
    """
    with open(path, encoding="utf-8", newline="") as f:
        rows = csv.DictReader(f)
        seeds = [
            {
                "id": r["id"],
                "name": r["name"].strip(),
                "schema": r["schema"],
                "aliases": [a.strip() for a in r["aliases"].split(";") if a.strip()],
            }
            for r in rows
            if r["schema"] in KEEP_SCHEMAS and r["name"].strip()
        ]
    return sorted(seeds, key=lambda s: s["id"])


def rng_for(seed: int, entry_id: str, category: str) -> random.Random:
    """Deterministic generator for one (entry, category). Same inputs -> same stream.

    `random.Random(str)` hashes the string with SHA-512, so it is stable across runs,
    machines and Python versions (unlike the built-in `hash()`, which is salted per process).
    """
    return random.Random(f"{seed}|{entry_id}|{category}")

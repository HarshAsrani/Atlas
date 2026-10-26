"""Dev pair builder: recall pairs (label 1) and negatives (label 0), each tied to one listed entity.

Callers pass dev seeds only (split == "dev"); the test set is never read here. Same seed and
same XML give the same pairs (seeds.rng_for).
"""

import hashlib

from atlas.perturb import CATEGORIES, collisions, make_common_name_fp
from atlas.seeds import name_index, rng_for

DRAWS_PER_PAIR = 50  # some seeds cannot produce a category (e.g. no non-Latin alias)


def file_sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def build_pairs(dev: list[dict], seed: int, n: int) -> list[dict]:
    """About n pairs: half recall positives (round-robin over the 6 categories), a quarter hard
    negatives (common_name_fp), and a quarter random controls. Each pair carries its collision flag.
    """
    index = name_index(dev)
    fp = make_common_name_fp(dev)
    n_pos, n_hard = n // 2, n // 4
    pairs = []

    cats = list(CATEGORIES)
    for k in range(n_pos):
        cat = cats[k % len(cats)]
        entity, (query, reason) = _draw(dev, CATEGORIES[cat], seed, f"pos{k}", cat)
        pairs.append(_pair(f"recall-{k:04d}", "recall", cat, 1, entity, query, reason, index))

    for k in range(n_hard):
        entity, (query, reason) = _draw(dev, fp, seed, f"hard{k}", "common_name_fp")
        pairs.append(
            _pair(f"hard-{k:04d}", "negative", "common_name_fp", 0, entity, query, reason, index)
        )

    for k in range(n - n_pos - n_hard):
        rng = rng_for(seed, f"ctrl{k}", "random_control")
        entity = rng.choice(dev)
        other = rng.choice([s for s in dev if s["id"] != entity["id"]])
        pairs.append(
            _pair(
                f"control-{k:04d}",
                "negative",
                "random_control",
                0,
                entity,
                other["name"],
                "random pair of listed names",
                index,
            )
        )
    return pairs


def _draw(dev, fn, seed, key, cat):
    """First seeded draw the generator can perturb: (entity, (query, reason))."""
    for attempt in range(DRAWS_PER_PAIR):
        rng = rng_for(seed, f"{key}:{attempt}", cat)
        entity = dev[rng.randrange(len(dev))]
        out = fn(entity, rng)
        if out:
            return entity, out
    raise RuntimeError(f"no {cat} pair for {key} after {DRAWS_PER_PAIR} draws")


def _pair(pair_id, set_name, cat, label, entity, query, reason, index):
    hits = collisions(index, query, entity["id"])
    return {
        "pair_id": pair_id,
        "set": set_name,
        "category": cat,
        "label": label,
        "entity_id": entity["id"],
        "query": query,
        "name": entity["name"],
        "reason": reason,
        "collision": bool(hits),
        "collision_ids": hits,
    }

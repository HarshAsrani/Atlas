"""Training triplets for the encoder (baseline 1, D-009): (anchor, positive, hard negative).

Built from TRAIN entities only; dev and test entities never appear. An anchor is a clean
perturbed query (any of the 7 positive categories) or an attacked one (only the nine attacks that
are NOT held out, `attacks.HELD_OUT`). The positive is the entity's primary name. The hard
negative is the most similar primary name (Jaro-Winkler) of a different entity, never one in the
same name cluster (a shared alias would make it a false negative).
"""

from rapidfuzz import process
from rapidfuzz.distance import JaroWinkler

from atlas.attacks import ATTACKS, HELD_OUT
from atlas.perturb import CATEGORIES, collisions
from atlas.seeds import norm_key, rng_for
from atlas.split import clusters

TRAIN_ATTACKS = [a for a in ATTACKS if a not in HELD_OUT]


def build_triplets(
    seeds: list[dict], index: dict, seed: int, clean_per_seed: int = 2, attacked_per_seed: int = 1
) -> list[dict]:
    """Rows (anchor, positive, negative, entity_id, source). `seeds` must be train seeds only;
    `index` is `name_index` of the WHOLE list, so an anchor that is also another entity's name
    is dropped."""
    root = clusters(seeds)
    keys = [norm_key(s["name"]) for s in seeds]
    rows = []
    for s in seeds:
        rng = rng_for(seed, s["id"], "train")
        made = []
        for cat, fn in CATEGORIES.items():
            out = fn(s, rng_for(seed, s["id"], cat))
            if out and not collisions(index, out[0], s["id"]):
                made.append((cat, out[0]))
        picked = rng.sample(made, min(clean_per_seed, len(made)))
        anchors = list(picked)
        for j in range(attacked_per_seed):
            if not picked:
                break
            _, query = picked[j % len(picked)]
            options = [
                (a, ATTACKS[a](query, rng_for(seed, f"{s['id']}|{j}|{a}", "train")))
                for a in TRAIN_ATTACKS
            ]
            options = [(a, o[0]) for a, o in options if o and not collisions(index, o[0], s["id"])]
            if options:
                a, attacked = rng.choice(options)
                anchors.append((f"attack:{a}", attacked))
        for source, anchor in anchors:
            hits = process.extract(norm_key(anchor), keys, scorer=JaroWinkler.similarity, limit=8)
            other = next((i for _, _, i in hits if root[seeds[i]["id"]] != root[s["id"]]), None)
            if other is None:
                continue
            rows.append(
                {
                    "anchor": anchor,
                    "positive": s["name"],
                    "negative": seeds[other]["name"],
                    "entity_id": s["id"],
                    "source": source,
                }
            )
    return rows

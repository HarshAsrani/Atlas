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
# D-027: the trained attacks the v1 encoder handles worst on dev (arm A2 samples them more often)
WEAK_ATTACKS = ("middle_truncation", "translit_collapse", "abbreviation", "legal_suffix")


def build_triplets(
    seeds: list[dict],
    index: dict,
    seed: int,
    clean_per_seed: int = 2,
    attacked_per_seed: int = 1,
    weak_boost: int = 1,
    stack: float = 0.0,
) -> list[dict]:
    """Rows (anchor, positive, negative, entity_id, source). `seeds` must be train seeds only;
    `index` is `name_index` of the WHOLE list, so an anchor that is also another entity's name
    is dropped. D-027 arm A2: `weak_boost` > 1 makes a `WEAK_ATTACKS` attack that many times as
    likely to be picked, and a share `stack` of attacked anchors get a second trained attack on
    top. The defaults reproduce the v1 triplets exactly."""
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
                if weak_boost > 1:
                    w = [weak_boost if a in WEAK_ATTACKS else 1 for a, _ in options]
                    a, attacked = rng.choices(options, weights=w)[0]
                else:
                    a, attacked = rng.choice(options)
                label = a
                if stack and rng.random() < stack:
                    b = rng.choice([x for x in TRAIN_ATTACKS if x != a])
                    out = ATTACKS[b](attacked, rng_for(seed, f"{s['id']}|{j}|{a}+{b}", "train"))
                    if out and not collisions(index, out[0], s["id"]):
                        attacked, label = out[0], f"{a}+{b}"
                anchors.append((f"attack:{label}", attacked))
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


def swap_negatives(rows: list[dict], seeds: list[dict], top: list[list[int]]) -> list[dict]:
    """Replace each row's hard negative with the first of its `top` candidates (indices into
    `seeds`, best first, e.g. from the trained encoder) that is a different name cluster from the
    row's entity. A row with no usable candidate keeps its old negative. D-027 arm A1."""
    root = clusters(seeds)
    out = []
    for r, cand in zip(rows, top, strict=True):
        other = next((i for i in cand if root[seeds[i]["id"]] != root[r["entity_id"]]), None)
        out.append({**r, "negative": seeds[other]["name"]} if other is not None else dict(r))
    return out

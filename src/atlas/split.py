"""Entity-level train / dev / test split (D-007): entities that share a name or alias stay together.

Clusters, not entities, are assigned, so no name or alias can appear in two splits.
Weak aliases count too: they are aliases, and sharing one still links two entities.
"""

import re

from atlas.seeds import rng_for

TRAIN_END, DEV_END = 0.70, 0.85  # cumulative cut points for 70 / 15 / 15


def _key(text: str) -> str:
    """Case-, punctuation- and spacing-insensitive form used to decide two names are shared."""
    return " ".join(re.findall(r"\w+", text.casefold()))


def clusters(seeds: list[dict]) -> dict[str, str]:
    """Map each seed id to a cluster root id. Entities linked by any shared name share a root."""
    parent = {s["id"]: s["id"] for s in seeds}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    owner: dict[str, str] = {}  # normalized name -> first entity id that has it
    for s in seeds:
        for text in [s["name"], *s["aliases"], *s["weak_aliases"]]:
            k = _key(text)
            if not k:
                continue
            if k in owner:
                parent[find(s["id"])] = find(owner[k])
            else:
                owner[k] = s["id"]
    groups: dict[str, list[str]] = {}
    for s in seeds:
        groups.setdefault(find(s["id"]), []).append(s["id"])
    # Root = lowest id in the cluster, so the result does not depend on input order.
    return {sid: min(m) for m in groups.values() for sid in m}


def assign_splits(seeds: list[dict], seed: int) -> dict[str, str]:
    """Return {entity id: "train" | "dev" | "test"} with about 70/15/15 of the entities.

    Clusters are shuffled with a seeded generator, then cut by where each cluster's midpoint falls
    in the running entity count. Same seed and same seeds list give the same split.
    """
    root = clusters(seeds)
    members: dict[str, list[str]] = {}
    for sid, r in root.items():
        members.setdefault(r, []).append(sid)
    order = sorted(members, key=lambda r: rng_for(seed, r, "split").random())

    out: dict[str, str] = {}
    done = 0
    for r in order:
        midpoint = (done + len(members[r]) / 2) / len(root)
        name = "train" if midpoint < TRAIN_END else "dev" if midpoint < DEV_END else "test"
        for sid in members[r]:
            out[sid] = name
        done += len(members[r])
    return out

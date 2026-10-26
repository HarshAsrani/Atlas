"""The 50-pair gold slice (D-007): a stratified sample of the TEST set for the owner to label.

The owner sees only (query, list_name) and judges whether the query plausibly refers to the
listed name. The generator's category and label stay in a key that is rebuilt from the same seed,
so the slice and its key never need to be stored together. Never used for tuning or selection.
"""

from atlas.seeds import rng_for

# "1"/"0" are accepted as same/different; anything else (e.g. "unsure") is left out of agreement
LABELS = {"same": 1, "different": 0, "1": 1, "0": 0}


def build_gold(
    recall: list[dict],
    panel: list[dict],
    list_name_of,
    seed: int,
    per_category: int = 5,
    per_kind: int = 3,
) -> tuple[list[dict], list[dict]]:
    """(blank rows, key rows). Rows are the test CSV rows (strings); collisions are left out.

    `list_name_of(panel_row)` gives the name shown beside a negative (its target, or for a
    control the nearest listed name). Order is shuffled so position says nothing.
    """
    picks = []
    for cat in sorted({r["category"] for r in recall}):
        rows = [r for r in recall if r["category"] == cat and r["collision"] == "False"]
        for r in rng_for(seed, cat, "gold").sample(rows, per_category):
            picks.append(("recall", cat, r["pair_id"], 1, r["query"], r["list_name"]))
    for kind in sorted({r["kind"] for r in panel}):
        rows = [r for r in panel if r["kind"] == kind and r["collision"] == "False"]
        for r in rng_for(seed, kind, "gold").sample(rows, per_kind):
            picks.append(("panel", kind, r["name_id"], 0, r["query"], list_name_of(r)))
    rng_for(seed, "order", "gold").shuffle(picks)
    blank, key = [], []
    for i, (source, group, src_id, label, query, list_name) in enumerate(picks, 1):
        gid = f"G{i:02d}"
        blank.append(
            {
                "gold_id": gid,
                "query": query,
                "list_name": list_name,
                "owner_label": "",
                "owner_note": "",
            }
        )
        key.append(
            {
                "gold_id": gid,
                "source": source,
                "group": group,
                "source_id": src_id,
                "generator_label": label,
            }
        )
    return blank, key

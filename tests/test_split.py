from atlas.split import assign_splits, clusters


def ent(i, name, aliases=(), weak=()):
    return {
        "id": str(i),
        "name": name,
        "schema": "Organization",
        "aliases": list(aliases),
        "weak_aliases": list(weak),
        "name_parts": [],
    }


def synthetic(n=1000):
    # Entities 50k and 50k+1 share a strong alias; 70k and 70k+1 share a weak alias.
    seeds = []
    for i in range(n):
        alias = [f"Alias {i - i % 50}"] if i % 50 in (0, 1) else []
        weak = [f"Nick {i - i % 70}"] if i % 70 in (0, 1) else []
        seeds.append(ent(i, f"Entity {i}", alias, weak))
    return seeds


def test_same_seed_same_split_and_other_seed_differs():
    seeds = synthetic()
    assert assign_splits(seeds, 0) == assign_splits(seeds, 0)
    assert assign_splits(seeds, 0) != assign_splits(seeds, 1)


def test_input_order_does_not_change_split():
    seeds = synthetic()
    assert assign_splits(seeds, 0) == assign_splits(list(reversed(seeds)), 0)


def test_shared_names_and_aliases_stay_in_one_split():
    seeds = synthetic()
    split = assign_splits(seeds, 0)
    assert split["0"] == split["1"]  # shared strong alias
    assert split["70"] == split["71"]  # shared weak alias
    by_root: dict[str, set[str]] = {}
    for sid, r in clusters(seeds).items():
        by_root.setdefault(r, set()).add(split[sid])
    assert all(len(v) == 1 for v in by_root.values())


def test_chains_are_one_cluster():
    seeds = [ent(1, "A", ["X"]), ent(2, "B", ["X", "Y"]), ent(3, "C", ["Y"])]
    root = clusters(seeds)
    assert root["1"] == root["2"] == root["3"]


def test_case_and_punctuation_do_not_split_a_match():
    seeds = [ent(1, "Acme, Ltd."), ent(2, "ACME LTD")]
    assert clusters(seeds)["1"] == clusters(seeds)["2"]


def test_proportions_are_close_to_70_15_15():
    split = assign_splits(synthetic(4000), 0)
    shares = {k: list(split.values()).count(k) / len(split) for k in ("train", "dev", "test")}
    assert abs(shares["train"] - 0.70) < 0.02
    assert abs(shares["dev"] - 0.15) < 0.02
    assert abs(shares["test"] - 0.15) < 0.02
    assert set(split) == {s["id"] for s in synthetic(4000)}  # every entity assigned exactly once

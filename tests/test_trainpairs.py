from atlas.seeds import name_index
from atlas.trainpairs import WEAK_ATTACKS, build_triplets, swap_negatives

GIVEN = ["Sergey", "Khalid", "Fatima", "Mohammad", "Andrey", "Valeria", "Ahmad", "Oleg"]


def org(i):
    return {
        "id": f"o{i}",
        "name": f"WORD{i} TRADE{i % 7} LTD",
        "schema": "Organization",
        "aliases": [],
        "weak_aliases": [],
        "name_parts": [("Entity Name", f"WORD{i} TRADE{i % 7} LTD")],
        "native_names": [],
    }


def person(i):
    given, last = GIVEN[i % len(GIVEN)], f"Surname{i}"
    return {
        "id": f"p{i}",
        "name": f"{given} {last.upper()}",
        "schema": "Person",
        "aliases": [f"Alias Name {i}"],
        "weak_aliases": [],
        "name_parts": [("First Name", given), ("Last Name", last)],
        "native_names": [],
    }


SEEDS = [person(i) for i in range(60)] + [org(i) for i in range(60)]
INDEX = name_index(SEEDS)


def test_defaults_are_deterministic_and_unchanged_by_the_new_options_at_rest():
    a = build_triplets(SEEDS, INDEX, 0)
    assert a == build_triplets(SEEDS, INDEX, 0, weak_boost=1, stack=0.0)
    assert a and all(r["negative"] != r["positive"] for r in a)


def test_weak_boost_makes_weak_attacks_more_common():
    def share(rows):
        att = [r["source"] for r in rows if r["source"].startswith("attack:")]
        return sum(s.removeprefix("attack:") in WEAK_ATTACKS for s in att) / len(att)

    base = build_triplets(SEEDS, INDEX, 0, attacked_per_seed=3)
    boosted = build_triplets(SEEDS, INDEX, 0, attacked_per_seed=3, weak_boost=5)
    assert share(boosted) > share(base)


def test_stack_adds_two_attack_anchors():
    rows = build_triplets(SEEDS, INDEX, 0, attacked_per_seed=3, stack=1.0)
    assert any("+" in r["source"] for r in rows)


def test_swap_negatives_takes_the_first_candidate_from_another_cluster():
    rows = [{"anchor": "x", "positive": "a", "negative": "old", "entity_id": "p0", "source": "s"}]
    ids = [s["id"] for s in SEEDS]
    top = [[ids.index("p0"), ids.index("p5"), ids.index("p6")]]  # p0 is the entity itself
    out = swap_negatives(rows, SEEDS, top)
    assert out[0]["negative"] == SEEDS[ids.index("p5")]["name"]
    assert swap_negatives(rows, SEEDS, [[ids.index("p0")]])[0]["negative"] == "old"  # no usable one

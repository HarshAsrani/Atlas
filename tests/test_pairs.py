from collections import Counter

from atlas.pairs import build_pairs
from atlas.perturb import CATEGORIES

DEV = [
    {
        "id": "p1",
        "name": "Sergey Ivanov",
        "schema": "Person",
        "aliases": ["Sergei Ivanov"],
        "weak_aliases": [],
        "name_parts": [("First Name", "Sergey"), ("Last Name", "Ivanov")],
    },
    {
        "id": "p2",
        "name": "Mohammed Ali Rashid",
        "schema": "Person",
        "aliases": ["Mohamed Rashid"],
        "weak_aliases": [],
        "name_parts": [("First Name", "Mohammed"), ("Middle Name", "Ali"), ("Last Name", "Rashid")],
    },
    {
        "id": "p3",
        "name": "Ana Garcia Lopez",
        "schema": "Person",
        "aliases": [],
        "weak_aliases": [],
        "name_parts": [("First Name", "Ana"), ("Last Name", "Lopez")],
    },
    {
        "id": "p4",
        "name": "Ivan Petrov",
        "schema": "Person",
        "aliases": ["Иван Петров"],
        "weak_aliases": [],
        "name_parts": [("First Name", "Ivan"), ("Last Name", "Petrov")],
    },
    {
        "id": "o1",
        "name": "Trading Group LLC",
        "schema": "Organization",
        "aliases": [],
        "weak_aliases": [],
        "name_parts": [],
    },
    {
        "id": "o2",
        "name": "Petrol Holding Ltd",
        "schema": "Organization",
        "aliases": [],
        "weak_aliases": [],
        "name_parts": [],
    },
]


def test_counts_and_labels():
    pairs = build_pairs(DEV, seed=0, n=40)
    assert len(pairs) == 40
    assert sum(p["label"] for p in pairs) == 20
    assert Counter(p["set"] for p in pairs) == {"recall": 20, "negative": 20}
    assert {p["category"] for p in pairs if p["set"] == "recall"} == set(CATEGORIES)


def test_same_seed_same_pairs():
    assert build_pairs(DEV, seed=0, n=40) == build_pairs(DEV, seed=0, n=40)
    assert build_pairs(DEV, seed=0, n=40) != build_pairs(DEV, seed=1, n=40)


def test_pairs_point_at_their_listed_entity():
    by_id = {s["id"]: s for s in DEV}
    for p in build_pairs(DEV, seed=0, n=40):
        assert p["name"] == by_id[p["entity_id"]]["name"]
        if p["label"] == 0:
            assert p["query"] != p["name"]


def test_shared_name_is_flagged_as_collision():
    dup = [
        {
            "id": "o1",
            "name": "Dup Name Co",
            "schema": "Organization",
            "aliases": ["Дубль Компания"],
            "weak_aliases": [],
            "name_parts": [],
        },
        {
            "id": "o2",
            "name": "Dup Name Co",
            "schema": "Organization",
            "aliases": ["Дубль Компания"],
            "weak_aliases": [],
            "name_parts": [],
        },
    ]
    pairs = build_pairs(DEV + dup, seed=0, n=40)
    hits = [p for p in pairs if p["query"].casefold() == "dup name co"]
    assert hits  # the seed is fixed, so this draw always includes one
    for p in hits:
        assert p["collision"] is True
        assert {"o1", "o2"} - {p["entity_id"]} <= set(p["collision_ids"])

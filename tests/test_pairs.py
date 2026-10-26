from atlas.pairs import (
    PANEL_SHARES,
    build_panel,
    build_recall,
    build_weak,
    edge_counts,
    near_duplicates,
)
from atlas.perturb import CATEGORIES
from atlas.seeds import name_index, norm_key

GIVEN = ["Sergey", "Khalid", "Fatima", "Mohammad", "Andrey", "Valeria", "Ahmad", "Oleg"]
FORMS = ["LTD", "LLC", "JSC", "CO"]


def person(i):
    given, last = GIVEN[i % len(GIVEN)], f"Surname{i}"
    return {
        "id": f"p{i}",
        "name": f"{given} {last.upper()}",
        "schema": "Person",
        "aliases": [f"Alias Name {i}", f"Алиас {i}", f"Сергей {last}"],
        "weak_aliases": [],
        "name_parts": [("First Name", given), ("Last Name", last)],
        "native_names": [f"Сергей {last.upper()}"],
    }


def org(i):
    return {
        "id": f"o{i}",
        "name": f"WORD{i} TRADE{i % 7} {FORMS[i % 4]}",
        "schema": "Organization",
        "aliases": [f"OTHERNAME {i}", f"ООО Слово{i}"],
        "weak_aliases": [],
        "name_parts": [("Entity Name", f"WORD{i} TRADE{i % 7} {FORMS[i % 4]}")],
        "native_names": [f"ООО Слово{i}"],
    }


SEEDS = [person(i) for i in range(80)] + [org(i) for i in range(80)]
INDEX = name_index(SEEDS)


def test_recall_has_equal_quotas_and_only_positives():
    rows = build_recall(SEEDS, INDEX, 0, 70)
    cats = list(CATEGORIES)
    assert {c: sum(r["category"] == c for r in rows) for c in cats} == dict.fromkeys(cats, 10)
    assert all(r["label"] == 1 for r in rows) and len({r["pair_id"] for r in rows}) == len(rows)


def test_recall_remainder_goes_to_first_categories():
    rows = build_recall(SEEDS, INDEX, 0, 73)
    assert [sum(r["category"] == c for r in rows) for c in CATEGORIES] == [
        11,
        11,
        11,
        10,
        10,
        10,
        10,
    ]


def test_recall_uses_only_the_given_seeds():
    subset = SEEDS[:40]
    ids = {s["id"] for s in subset}
    assert {r["seed_id"] for r in build_recall(subset, INDEX, 0, 70)} <= ids


def test_same_seed_same_pairs_and_other_seed_differs():
    assert build_recall(SEEDS, INDEX, 0, 70) == build_recall(SEEDS, INDEX, 0, 70)
    assert build_recall(SEEDS, INDEX, 0, 70) != build_recall(SEEDS, INDEX, 1, 70)
    assert build_panel(SEEDS, INDEX, 0, 100) == build_panel(SEEDS, INDEX, 0, 100)


def test_a_query_that_matches_another_listed_entry_is_flagged():
    twin = {**person(0), "id": "twin", "aliases": [], "native_names": []}  # same name as p0
    seeds = SEEDS + [twin]
    rows = build_recall(seeds, name_index(seeds), 0, 700)
    flagged = [r for r in rows if r["category"] == "exact" and r["seed_id"] in ("p0", "twin")]
    assert len(flagged) == 1 and flagged[0]["collision"]  # one pair per string; it is flagged
    assert flagged[0]["collision_ids"] == ({"twin", "p0"} - {flagged[0]["seed_id"]}).pop()


def test_panel_counts_follow_the_shares_and_names_are_unique():
    panel = build_panel(SEEDS, INDEX, 0, 100)
    for kind, share in PANEL_SHARES[:-1]:
        assert sum(r["kind"] == kind for r in panel) <= int(100 * share)
    assert len({norm_key(r["query"]) for r in panel}) == len(panel)
    assert {r["kind"] for r in panel} == {k for k, _ in PANEL_SHARES}


def test_controls_are_never_listed_names_and_hard_negatives_have_a_target():
    panel = build_panel(SEEDS, INDEX, 0, 200)
    for r in panel:
        if r["kind"].startswith("control"):
            assert norm_key(r["query"]) not in INDEX and r["target_id"] == ""
        else:
            assert r["target_id"] in {s["id"] for s in SEEDS}
            assert r["target_id"] not in INDEX.get(
                norm_key(r["query"]), []
            )  # never the target itself


def test_surname_hard_keeps_the_surname_and_org_form_hard_keeps_the_form():
    panel = build_panel(SEEDS, INDEX, 0, 200)
    by_id = {s["id"]: s for s in SEEDS}
    for r in panel:
        t = by_id.get(r["target_id"])
        if r["kind"] == "surname_hard":
            assert r["query"].split()[-1] == t["name"].split()[-1]
        if r["kind"] == "org_form_hard":
            assert r["query"].split()[-1] == t["name"].split()[-1]  # the legal form


def test_one_pair_per_query_string_across_categories():  # Day 15: a duplicate in the test set
    twin = {**person(0), "id": "twin", "aliases": [], "native_names": []}  # same name as p0
    seeds = SEEDS + [twin]
    rows = build_recall(seeds, name_index(seeds), 0, 700)
    keys = [norm_key(r["query"]) for r in rows]
    assert len(keys) == len(set(keys))


def test_panel_never_reuses_a_recall_query():  # Day 15: one string both positive and negative
    rows = build_recall(SEEDS, INDEX, 0, 70)
    avoid = frozenset(norm_key(r["query"]) for r in rows)
    panel = build_panel(SEEDS, INDEX, 0, 200, avoid=avoid)
    assert not avoid & {norm_key(r["query"]) for r in panel}


def test_weak_set_uses_weak_aliases_only_one_per_entity():
    seeds = [{**person(i), "weak_aliases": [f"Nick{i}"]} for i in range(30)] + [person(99)]
    rows = build_weak(seeds, name_index(seeds), 0, 20)
    assert len(rows) == 20 and all(r["category"] == "weak_alias" and r["label"] == 1 for r in rows)
    assert all(r["query"] == f"Nick{r['seed_id'][1:]}" for r in rows)
    assert len({r["seed_id"] for r in rows}) == 20 and "p99" not in {r["seed_id"] for r in rows}


def test_edge_counts_and_near_duplicates():
    rows = [
        {"query": "Ali", "seed_id": "a"},
        {"query": "Ali Hassan Mohammed Al Rashid Bin Said Al Sabah", "seed_id": "b"},
        {"query": "Ali Hassan Mohammed Al Rashid Bin Said Al Sabaah", "seed_id": "c"},
        {"query": "Ali Hassan Mohammed Al Rashid Bin Said Al Sabaah", "seed_id": "c"},
    ]
    assert edge_counts(rows) == {"single_token": 1, "under_5_chars": 1, "8_plus_tokens": 3}
    assert near_duplicates(rows) == 2  # b~c twice (same entity pair c~c is not counted)

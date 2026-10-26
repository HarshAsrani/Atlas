import pytest

from atlas.gold import build_gold
from atlas.stats import wilson

CATS = ["exact", "typo", "alias"]
KINDS = ["control_org", "given_hard"]


def recall(n_per=8):
    return [
        {
            "pair_id": f"R{c}{i}",
            "category": c,
            "query": f"q {c} {i}",
            "list_name": f"name {c} {i}",
            "collision": "True" if i == 0 else "False",
        }
        for c in CATS
        for i in range(n_per)
    ]


def panel(n_per=8):
    return [
        {
            "name_id": f"N{k}{i}",
            "kind": k,
            "query": f"n {k} {i}",
            "target_id": "",
            "collision": "True" if i == 0 else "False",
        }
        for k in KINDS
        for i in range(n_per)
    ]


def test_gold_is_stratified_and_leaves_collisions_out():
    blank, key = build_gold(recall(), panel(), lambda r: "nearest", 0, per_category=3, per_kind=2)
    assert len(blank) == len(key) == 3 * 3 + 2 * 2
    groups = [k["group"] for k in key]
    assert {g: groups.count(g) for g in CATS + KINDS} == {
        **dict.fromkeys(CATS, 3),
        **dict.fromkeys(KINDS, 2),
    }
    assert not any(k["source_id"].endswith("0") for k in key)  # i == 0 rows are the collisions


def test_blank_rows_hide_the_category_and_the_label():
    blank, key = build_gold(recall(), panel(), lambda r: "nearest", 0, 3, 2)
    assert set(blank[0]) == {"gold_id", "query", "list_name", "owner_label", "owner_note"}
    assert all(b["owner_label"] == "" for b in blank)
    assert [b["gold_id"] for b in blank] == [k["gold_id"] for k in key]
    assert {k["generator_label"] for k in key} == {0, 1}


def test_gold_is_deterministic_shuffled_and_negatives_show_a_list_name():
    a = build_gold(recall(), panel(), lambda r: "nearest", 0, 3, 2)
    assert a == build_gold(recall(), panel(), lambda r: "nearest", 0, 3, 2)
    assert a != build_gold(recall(), panel(), lambda r: "nearest", 1, 3, 2)
    sources = [k["source"] for k in a[1]]
    assert sources != sorted(sources)  # not grouped: position says nothing
    assert all(
        b["list_name"] == "nearest" for b, k in zip(*a, strict=True) if k["source"] == "panel"
    )


def test_wilson_interval():
    assert wilson(0, 0) == (0.0, 1.0)
    lo, hi = wilson(5, 5)
    assert lo == pytest.approx(0.566, abs=0.002) and hi == 1.0
    assert wilson(0, 10)[0] == 0.0
    lo, hi = wilson(45, 50)
    assert lo < 0.9 < hi

"""Checks for score-blind external-pair preparation rules."""

import gzip
import json

import pytest
from scripts.phase3_opensanctions_components import build_components
from scripts.phase3_opensanctions_overlap import AtlasOverlap
from scripts.phase3_opensanctions_pairs_select import caption_pair_key
from scripts.phase3_opensanctions_review_check import validate_rows
from scripts.phase3_opensanctions_stage1 import STAGE_COUNTS, hash_priority, stage_ids


def test_positive_links_merge_components_but_negative_links_do_not(tmp_path):
    path = tmp_path / "pairs.json.gz"
    rows = [
        {
            "left": {"id": "a", "referents": ["a-old"]},
            "right": {"id": "b", "referents": []},
            "judgement": "positive",
        },
        {
            "left": {"id": "b", "referents": []},
            "right": {"id": "c", "referents": []},
            "judgement": "negative",
        },
    ]
    with gzip.open(path, "wt") as target:
        for row in rows:
            target.write(json.dumps(row) + "\n")
    graph = build_components(path)
    assert graph.find("a") == graph.find("a-old") == graph.find("b")
    assert graph.find("c") != graph.find("b")


def test_overlap_checks_transliteration_order_and_near_names():
    index = AtlasOverlap(["José Álvarez", "Ivan Petrov", "John Smith"])
    assert index.match(["Alvarez Jose"])[0] == "transliterated_or_ordered_exact"
    assert index.match(["Иван Петров"])[0] == "transliterated_or_ordered_exact"
    assert index.match(["John Smyth"])[0] == "fuzzy"
    assert index.match(["John Smith abcdefghijklmnop"])[0] == "fuzzy"
    assert index.match(["Completely Different"]) is None
    assert caption_pair_key("José Álvarez", "Ivan Petrov") == caption_pair_key(
        "Иван Петров", "Alvarez Jose"
    )


def test_blind_review_check_detects_disagreement_flags_and_incomplete_rows():
    blind, key, owner = [], [], []
    cells = [
        ("person", "positive", 200),
        ("person", "negative", 200),
        ("organization", "positive", 100),
        ("organization", "negative", 100),
    ]
    for stratum, judgement, count in cells:
        for _ in range(count):
            review_id = f"OSR{len(blind) + 1:04d}"
            pair_id = f"pair-{len(blind) + 1}"
            blind.append({"review_id": review_id, "pair_id": pair_id})
            key.append(
                {
                    "review_id": review_id,
                    "pair_id": pair_id,
                    "stratum": stratum,
                    "upstream_judgement": judgement,
                }
            )
            owner.append(
                {
                    "review_id": review_id,
                    "same_entity": "yes" if judgement == "positive" else "no",
                    "confidence": "high",
                    "name_only_ambiguous": "no",
                    "possible_atlas_overlap": "no",
                    "reason": "Reviewed metadata",
                }
            )
    owner[0]["same_entity"] = "no"
    owner[1]["same_entity"] = "uncertain"
    owner[2]["possible_atlas_overlap"] = "yes"
    report = validate_rows(blind, key, owner)
    assert report["disagreement_ids"] == ["OSR0001"]
    assert report["uncertain_ids"] == ["OSR0002"]
    assert report["possible_atlas_overlap_ids"] == ["OSR0003"]
    assert report["review_flags_by_cell"]["person:positive"] == {
        "label_disagreement": 1,
        "possible_atlas_overlap": 1,
        "uncertain": 1,
    }
    first_stage = [*range(100), *range(200, 300), *range(400, 450), *range(500, 550)]
    staged = validate_rows(
        [blind[index] for index in first_stage],
        [key[index] for index in first_stage],
        [owner[index] for index in first_stage],
        STAGE_COUNTS,
    )
    assert staged["review_count"] == 300
    owner[3]["reason"] = ""
    with pytest.raises(ValueError, match="1 review rows"):
        validate_rows(blind, key, owner)


def test_stage_one_is_nested_and_hash_selected_within_each_cell():
    key = [
        {
            "review_id": f"R{index:04d}",
            "pair_id": f"pair-{index}",
            "stratum": stratum,
            "upstream_judgement": judgement,
        }
        for stratum, judgement, count, start in (
            ("person", "positive", 200, 0),
            ("person", "negative", 200, 200),
            ("organization", "positive", 100, 400),
            ("organization", "negative", 100, 500),
        )
        for index in range(start, start + count)
    ]
    selected = stage_ids(key)
    assert len(selected) == 300
    assert stage_ids(list(reversed(key))) == selected
    for cell, target in STAGE_COUNTS.items():
        stratum, judgement = cell.split(":")
        ordered = sorted(
            (
                row
                for row in key
                if row["stratum"] == stratum and row["upstream_judgement"] == judgement
            ),
            key=lambda row: hash_priority(row["pair_id"]),
        )
        assert selected & {row["review_id"] for row in ordered} == {
            row["review_id"] for row in ordered[:target]
        }

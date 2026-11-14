"""Split Pairs v1 by identity and name reuse before any external scoring."""

import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from scripts.phase3_dev_router import sha256
from scripts.phase3_opensanctions_components import rows
from scripts.phase3_opensanctions_pairs_screen import name_values
from scripts.phase3_opensanctions_review import BLIND, MANIFEST, SELECTION
from unidecode import unidecode

from atlas.seeds import norm_key

ROOT = Path(__file__).resolve().parents[1]
PAIRS = ROOT / "data/private/opensanctions_pairs_v1.json.gz"
PRIVATE_OUT = ROOT / "data/private/opensanctions_pairs_exploratory_split.json"
PUBLIC_OUT = ROOT / "data/results/phase3_opensanctions_exploratory_split_manifest.json"
SEED = "atlas-phase3-pairs-exploratory-split-v1"
TARGET = {
    "person:positive": 750,
    "person:negative": 750,
    "organization:positive": 250,
    "organization:negative": 250,
}


class Groups:
    def __init__(self, count: int) -> None:
        self.parent = list(range(count))

    def find(self, index: int) -> int:
        while self.parent[index] != index:
            self.parent[index] = self.parent[self.parent[index]]
            index = self.parent[index]
        return index

    def join(self, a: int, b: int) -> None:
        self.parent[self.find(a)] = self.find(b)


def cell(item: dict) -> str:
    return f"{item['stratum']}:{item['judgement']}"


def groups_for(selected: list[dict], source_rows: dict[int, dict]) -> list[list[int]]:
    union = Groups(len(selected))
    seen: dict[str, int] = {}
    for index, item in enumerate(selected):
        keys = {"component:" + value for value in item["component_sha256"]}
        source = source_rows[item["row_number"]]
        for entity in (source["left"], source["right"]):
            for value in name_values(entity):
                name = norm_key(unidecode(value))
                if name:
                    keys.update(("name:" + name, "name:" + " ".join(sorted(name.split()))))
        for key in keys:
            if key in seen:
                union.join(index, seen[key])
            else:
                seen[key] = index
    result: dict[int, list[int]] = defaultdict(list)
    for index in range(len(selected)):
        result[union.find(index)].append(index)
    return list(result.values())


def choose(selected: list[dict], groups: list[list[int]], reserve: set[str]) -> set[int]:
    if len(reserve) != 600 or not reserve <= {r["pair_id"] for r in selected}:
        raise ValueError("The fixed 600-row review reserve is missing")
    eligible = [g for g in groups if all(selected[i]["pair_id"] not in reserve for i in g)]
    eligible.sort(
        key=lambda g: hashlib.sha256(
            (SEED + "\0" + min(selected[i]["pair_id"] for i in g)).encode()
        ).hexdigest()
    )
    chosen: set[int] = set()
    counts: Counter[str] = Counter()
    for group in eligible:
        amounts = Counter(cell(selected[i]) for i in group)
        if any(counts[c] < TARGET[c] for c in amounts) and all(
            counts[c] + amount <= TARGET[c] for c, amount in amounts.items()
        ):
            chosen.update(group)
            counts.update(amounts)
    if any(counts[c] < 0.95 * target for c, target in TARGET.items()):
        raise ValueError(f"Component-disjoint split misses target cells: {dict(counts)}")
    assert all(selected[i]["pair_id"] not in reserve for i in chosen)
    assert all(set(g) <= chosen or set(g).isdisjoint(chosen) for g in groups)
    return chosen


def check_sources(selected: list[dict], chosen: set[int]) -> dict:
    full_cells: Counter[str] = Counter()
    selected_cells: Counter[str] = Counter()
    full_sources: Counter[tuple[str, str]] = Counter()
    selected_sources: Counter[tuple[str, str]] = Counter()
    for index, item in enumerate(selected):
        key = cell(item)
        full_cells[key] += 1
        selected_cells[key] += index in chosen
        for source in set(item["datasets"]):
            full_sources[key, source] += 1
            selected_sources[key, source] += index in chosen
    checked = {}
    for (key, source), count in sorted(full_sources.items()):
        frame = count / full_cells[key]
        if frame < 0.05:
            continue
        exploratory = selected_sources[key, source] / selected_cells[key]
        delta = abs(exploratory - frame)
        checked[f"{key}:{source}"] = {
            "full_fraction": frame,
            "exploratory_fraction": exploratory,
            "absolute_difference": delta,
        }
        if delta > 0.05:
            raise ValueError(f"Major source balance failed for {key}:{source}: {delta:.4f}")
    return checked


def main() -> None:
    if PRIVATE_OUT.exists() or PUBLIC_OUT.exists():
        raise FileExistsError("Refusing to overwrite an exploratory split")
    selection = json.loads(SELECTION.read_text())
    review = json.loads(MANIFEST.read_text())
    if (
        sha256(PAIRS) != selection["source_sha256"]
        or review["input_sha256"]["candidate_selection"] != sha256(SELECTION)
        or review["blind_draft_sha256"] != sha256(BLIND)
    ):
        raise ValueError("Pinned source, selection, or review reserve changed")
    selected = selection["selected_rows"]
    if (
        len(selected) != 8000
        or Counter(map(cell, selected))
        != {
            "person:positive": 3000,
            "person:negative": 3000,
            "organization:positive": 1000,
            "organization:negative": 1000,
        }
        or len({r["pair_id"] for r in selected}) != 8000
    ):
        raise ValueError("The fixed 8,000-pair frame changed")
    with BLIND.open(newline="") as source:
        reserve = {row["pair_id"] for row in csv.DictReader(source)}
    numbers = {r["row_number"] for r in selected}
    source_rows = {n: row for n, row in rows(PAIRS) if n in numbers}
    if source_rows.keys() != numbers:
        raise ValueError("Selected source rows are missing")
    groups = groups_for(selected, source_rows)
    chosen = choose(selected, groups, reserve)
    balance = check_sources(selected, chosen)
    group_id = {i: min(selected[j]["pair_id"] for j in group) for group in groups for i in group}
    exploratory = [
        {
            "pair_id": r["pair_id"],
            "row_number": r["row_number"],
            "stratum": r["stratum"],
            "upstream_judgement": r["judgement"],
            "name_group_id": group_id[i],
        }
        for i, r in enumerate(selected)
        if i in chosen
    ]
    holdout = [r["pair_id"] for i, r in enumerate(selected) if i not in chosen]
    assert len(exploratory) + len(holdout) == 8000
    PRIVATE_OUT.write_text(
        json.dumps(
            {"exploratory_rows": exploratory, "sealed_holdout_pair_ids": holdout},
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    PUBLIC_OUT.write_text(
        json.dumps(
            {
                "status": "score_blind_exploratory_split_ready_no_external_scores",
                "scope": "Raw upstream-label exploration only; all 600 review rows sealed",
                "split_seed": SEED,
                "target_by_cell": TARGET,
                "minimum_cell_target_fraction": 0.95,
                "major_source_minimum_fraction": 0.05,
                "major_source_absolute_tolerance": 0.05,
                "exploratory_counts": dict(
                    sorted(
                        Counter(
                            r["stratum"] + ":" + r["upstream_judgement"] for r in exploratory
                        ).items()
                    )
                ),
                "exploratory_count": len(exploratory),
                "sealed_holdout_count": len(holdout),
                "review_reserve_in_holdout": len(reserve),
                "allocation_group_count": len(groups),
                "largest_group_pairs": max(map(len, groups)),
                "major_source_balance": balance,
                "input_sha256": {
                    "pairs_json_gz": sha256(PAIRS),
                    "candidate_selection": sha256(SELECTION),
                    "review_reserve_manifest": sha256(MANIFEST),
                    "review_reserve_blind": sha256(BLIND),
                },
                "private_split_sha256": sha256(PRIVATE_OUT),
                "script_sha256": sha256(Path(__file__)),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    print(f"Saved score-blind split: {len(exploratory)} exploratory, {len(holdout)} sealed")


if __name__ == "__main__":
    main()

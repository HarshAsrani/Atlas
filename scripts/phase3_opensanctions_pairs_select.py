"""Select score-blind Pairs v1 candidates for person and organization label review.

This is a candidate selection, not the final locked scoring manifest. Raw names stay
in the gated source archive; the JSON output contains row indices and hashes only.
"""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from scripts.phase3_dev_router import sha256
from scripts.phase3_opensanctions_components import build_components, rows
from scripts.phase3_opensanctions_overlap import FUZZY_THRESHOLD, AtlasOverlap
from scripts.phase3_opensanctions_pairs_screen import name_values
from unidecode import unidecode

from atlas.seeds import load_seeds, norm_key

ROOT = Path(__file__).resolve().parents[1]
XML = ROOT / "data/raw/treasury/sdn_enhanced.xml"
SPLIT = ROOT / "data/splits/split_v1.csv"
RESULTS = ROOT / "data/results"
SCREEN = RESULTS / "phase3_opensanctions_pairs_screen.json"
GRAPH = RESULTS / "phase3_opensanctions_components.json"
OUT = RESULTS / "phase3_opensanctions_pairs_candidate_selection.json"
SOURCE_SHA256 = "4044cf5f6edb0d2cdccf11326063f905408224c3b2fe261baa0d779d80a0edd1"
REVISION = "836dd9d1f0d91f479f275765ac428cca0a6f19cb"
SEED = "atlas-phase3-opensanctions-pairs-v1"
TARGETS = {
    ("person", "negative"): 3000,
    ("organization", "negative"): 1000,
    ("person", "positive"): 3000,
    ("organization", "positive"): 1000,
}
ORDER = tuple(TARGETS)
ORGANIZATION = {"Company", "Organization", "LegalEntity", "PublicBody"}


def cell(row: dict) -> tuple[str, str] | None:
    left, right = row["left"], row["right"]
    if left["schema"] == right["schema"] == "Person":
        return "person", row["judgement"]
    if left["schema"] in ORGANIZATION and right["schema"] in ORGANIZATION:
        return "organization", row["judgement"]
    return None


def priority(number: int, left_id: str, right_id: str) -> str:
    payload = f"{SEED}\0{SOURCE_SHA256}\0{number}\0{left_id}\0{right_id}"
    return hashlib.sha256(payload.encode()).hexdigest()


def caption_pair_key(left: str, right: str) -> tuple[str, str]:
    names = [" ".join(sorted(norm_key(unidecode(value)).split())) for value in (left, right)]
    return tuple(sorted(names))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pairs", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(f"Refusing to overwrite {args.out}")
    if sha256(args.pairs) != SOURCE_SHA256:
        raise ValueError("OpenSanctions Pairs archive differs from pinned v1 bytes")
    screen = json.loads(SCREEN.read_text())
    graph = json.loads(GRAPH.read_text())
    if (
        screen["input_sha256"]["pairs_json_gz"] != SOURCE_SHA256
        or graph["input_sha256"]["pairs_json_gz"] != SOURCE_SHA256
        or screen["dataset_revision"] != REVISION
    ):
        raise ValueError("The preliminary source and graph audits are not aligned")

    components = build_components(args.pairs)
    seeds = load_seeds(str(XML))
    atlas_ids = {f"ofac-{seed['id']}" for seed in seeds}
    atlas_names = [
        name
        for seed in seeds
        for name in (
            seed["name"],
            *seed["aliases"],
            *seed["weak_aliases"],
            *seed["native_names"],
        )
    ]
    exact = {norm_key(name) for name in atlas_names} - {""}
    overlap = AtlasOverlap(atlas_names)
    pools: dict[tuple[str, str], list[dict]] = defaultdict(list)
    stage_counts = Counter()
    for number, row in rows(args.pairs):
        group = cell(row)
        if group is None:
            continue
        stage_counts[f"{group}:seen"] += 1
        left, right = row["left"], row["right"]
        left_names, right_names = name_values(left), name_values(right)
        if any(
            len(norm_key(unidecode(value))) < 4 for value in (left["caption"], right["caption"])
        ):
            stage_counts[f"{group}:unusable_caption"] += 1
            continue
        ids = {
            value
            for entity in (left, right)
            for value in (entity["id"], *entity["referents"])
            if isinstance(value, str)
        }
        if (
            ids & atlas_ids
            or any(value.casefold().startswith("ofac-") for value in ids)
            or any("us_ofac_sdn" in entity.get("datasets", ()) for entity in (left, right))
        ):
            stage_counts[f"{group}:ofac_source"] += 1
            continue
        if any(norm_key(value) in exact for value in (*left_names, *right_names)):
            stage_counts[f"{group}:exact_atlas_name"] += 1
            continue
        left_component = components.find(left["id"])
        right_component = components.find(right["id"])
        if group[1] == "negative" and left_component == right_component:
            stage_counts[f"{group}:contradictory_negative"] += 1
            continue
        sources = sorted(set(left.get("datasets", ())) | set(right.get("datasets", ())))
        pools[group].append(
            {
                "number": number,
                "priority": priority(number, left["id"], right["id"]),
                "components": (left_component, right_component),
                "sources": sources or ["unknown"],
                "caption_pair": caption_pair_key(left["caption"], right["caption"]),
                "names": (*left_names, *right_names),
            }
        )
        stage_counts[f"{group}:pre_fuzzy_pool"] += 1

    for group in ORDER:
        expected = sum(
            value
            for key, value in screen["survivor_schema_counts"].items()
            if key.endswith(f":{group[1]}")
            and (
                (group[0] == "person" and key.startswith("Person:Person:"))
                or (
                    group[0] == "organization"
                    and all(schema in ORGANIZATION for schema in key.split(":")[:2])
                )
            )
        )
        if stage_counts[f"{group}:pre_fuzzy_pool"] > expected:
            raise ValueError(f"More candidate rows than preliminary screen for {group}")

    selected: dict[tuple[str, str], list[dict]] = {}
    used_components = set()
    used_caption_pairs = set()
    skip_counts = Counter()
    source_counts: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for group in ORDER:
        selected[group] = []
        target = (
            TARGETS[group]
            if group[1] == "negative"
            else min(TARGETS[group], len(selected[(group[0], "negative")]))
        )
        source_cap = target // 2
        for considered, candidate in enumerate(
            sorted(pools[group], key=lambda item: item["priority"]), 1
        ):
            if len(selected[group]) == target:
                break
            if considered % 1000 == 0:
                print(
                    f"{group}: considered {considered}/{len(pools[group])}, "
                    f"selected {len(selected[group])}/{target}",
                    flush=True,
                )
            if any(component in used_components for component in candidate["components"]):
                skip_counts[f"{group}:component_reuse"] += 1
                continue
            if candidate["caption_pair"] in used_caption_pairs:
                skip_counts[f"{group}:duplicate_caption_pair"] += 1
                continue
            if any(source_counts[group][source] >= source_cap for source in candidate["sources"]):
                skip_counts[f"{group}:source_cap"] += 1
                continue
            hit = overlap.match(candidate["names"])
            if hit:
                skip_counts[f"{group}:atlas_{hit[0]}"] += 1
                continue
            selected[group].append(
                {
                    "pair_id": f"OSV1-{candidate['number']:07d}",
                    "row_number": candidate["number"],
                    "stratum": group[0],
                    "judgement": group[1],
                    "priority_sha256": candidate["priority"],
                    "component_sha256": [
                        hashlib.sha256(value.encode()).hexdigest()
                        for value in candidate["components"]
                    ],
                    "datasets": candidate["sources"],
                }
            )
            used_components.update(candidate["components"])
            used_caption_pairs.add(candidate["caption_pair"])
            source_counts[group].update(candidate["sources"])
    report = {
        "status": "candidate_selection_pending_score_blind_review",
        "scope": "Pinned external pair IDs only; no name-model scores or raw names in this JSON",
        "dataset_revision": REVISION,
        "source_sha256": SOURCE_SHA256,
        "selection_seed": SEED,
        "target_by_cell": {str(key): target for key, target in TARGETS.items()},
        "source_presence_cap_fraction": 0.5,
        "fuzzy_rule": {
            "normalization": "NFKD, diacritic removal, Unidecode, token order",
            "rapidfuzz_wratio_min": FUZZY_THRESHOLD,
            "candidate_block": "all shared character trigrams",
        },
        "stage_counts": dict(sorted(stage_counts.items())),
        "selection_skip_counts": dict(sorted(skip_counts.items())),
        "selected_counts": {str(group): len(items) for group, items in selected.items()},
        "selected_source_presence": {
            str(group): dict(sorted(counts.items())) for group, counts in source_counts.items()
        },
        "selected_rows": [item for group in ORDER for item in selected[group]],
        "input_sha256": {
            "pairs_json_gz": SOURCE_SHA256,
            **{str(path.relative_to(ROOT)): sha256(path) for path in (XML, SPLIT, SCREEN, GRAPH)},
        },
        "selection_script_sha256": sha256(Path(__file__)),
        "component_script_sha256": sha256(ROOT / "scripts/phase3_opensanctions_components.py"),
        "overlap_script_sha256": sha256(ROOT / "scripts/phase3_opensanctions_overlap.py"),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {args.out}: {report['selected_counts']}")


if __name__ == "__main__":
    main()

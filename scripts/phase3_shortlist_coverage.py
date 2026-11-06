"""Measure the D-028 top-five retrieval ceiling from saved dev candidates only."""

import hashlib
import json
from collections import defaultdict
from pathlib import Path

from atlas.evalio import read_rows
from atlas.seeds import DEFAULT_XML, load_seeds, rng_for
from atlas.stats import ci

ROOT = Path(__file__).resolve().parents[1]
PAIRS = ROOT / "data/pairs"
XML = ROOT / DEFAULT_XML
CANDIDATES = ROOT / "data/results/qwen_d028_1epoch/dev_candidates.csv"
OTHER_CANDIDATES = ROOT / "data/results/qwen_d028_3epoch/dev_candidates.csv"
OUTPUT = ROOT / "data/results/dev_d028_top5_coverage.json"
BOOT = 2000


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def coverage(
    rows: list[dict], candidates: dict[str, list[str]], names: dict[str, set[str]], label: str
) -> dict:
    groups: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    for row in rows:
        query_id = row.get("attacked_id", row.get("pair_id"))
        target = names[row["seed_id"]]
        ranked = candidates[query_id]
        group = groups[row["seed_id"]]
        group[0] += 1
        for index, k in enumerate((1, 3, 5), 1):
            group[index] += any(name in target for name in ranked[:k])
    if not rows:
        raise ValueError(f"No positive rows for {label}")
    values = list(groups.values())
    samples = {str(k): [] for k in (1, 3, 5)}
    rng = rng_for(0, "phase3_shortlist", label)
    for _ in range(BOOT):
        drawn = rng.choices(values, k=len(values))
        denominator = sum(group[0] for group in drawn)
        for index, k in enumerate((1, 3, 5), 1):
            samples[str(k)].append(sum(group[index] for group in drawn) / denominator)
    return {
        "rows": len(rows),
        "entities": len(values),
        "top_k": {
            str(k): sum(group[index] for group in values) / len(rows)
            for index, k in enumerate((1, 3, 5), 1)
        },
        "top_k_ci_95": {k: ci(sample) for k, sample in samples.items()},
    }


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUTPUT}")
    if sha256(CANDIDATES) != sha256(OTHER_CANDIDATES):
        raise ValueError("The two saved Qwen dev runs used different D-028 shortlists")

    seeds = load_seeds(str(XML))
    names = {s["id"]: {s["name"], *s["aliases"]} for s in seeds}
    ranked: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for row in read_rows(CANDIDATES):
        ranked[row["id"]].append((int(row["rank"]), row["candidate"]))
    candidates = {}
    for query_id, items in ranked.items():
        items.sort()
        if [rank for rank, _ in items] != [1, 2, 3, 4, 5]:
            raise ValueError(f"Incomplete top-five shortlist for {query_id}")
        candidates[query_id] = [name for _, name in items]

    recall_path = PAIRS / "dev_recall.csv"
    attacked_path = PAIRS / "dev_attacked.csv"
    clean = [r for r in read_rows(recall_path) if r["collision"] == "False"]
    attacked = [r for r in read_rows(attacked_path) if r["collision"] == "False"]
    positive_ids = {r["pair_id"] for r in clean} | {r["attacked_id"] for r in attacked}
    if (
        not positive_ids <= candidates.keys()
        or not {r["seed_id"] for r in clean + attacked} <= names.keys()
    ):
        raise ValueError("A positive query or its target entity is missing")

    by_attack = {
        attack: coverage([r for r in attacked if r["attack"] == attack], candidates, names, attack)
        for attack in sorted({r["attack"] for r in attacked})
    }
    result = {
        "purpose": "Dev-only upper bound from D-028 seed-0 cosine top-five candidates",
        "definition": (
            "A hit means a candidate string is the target entity's primary name or strong alias; "
            "no judge score or threshold is used."
        ),
        "bootstrap_replicates": BOOT,
        "bootstrap_cluster": "seed_id (entity)",
        "clean": coverage(clean, candidates, names, "clean"),
        "attacked": coverage(attacked, candidates, names, "attacked"),
        "by_attack": by_attack,
        "input_sha256": {
            str(path.relative_to(ROOT)): sha256(path)
            for path in (XML, recall_path, attacked_path, CANDIDATES, Path(__file__).resolve())
        },
    }
    OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(f"Saved {OUTPUT}")
    for part in ("clean", "attacked"):
        print(f"{part}: n={result[part]['rows']} top-1/3/5={result[part]['top_k']}")


if __name__ == "__main__":
    main()

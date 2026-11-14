"""Derive identity components from pinned Pairs v1 IDs, referents, and positive links.

The pinned v1 archive has no cluster file. Negative links never merge components.
This code reads labels and identifiers only; it does not score a name model.
"""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path

from scripts.phase3_dev_router import sha256

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/results/phase3_opensanctions_components.json"


class Components:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}
        self.size: dict[str, int] = {}

    def find(self, value: str) -> str:
        if value not in self.parent:
            self.parent[value] = value
            self.size[value] = 1
        root = value
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[value] != root:
            next_value = self.parent[value]
            self.parent[value] = root
            value = next_value
        return root

    def union(self, left: str, right: str) -> None:
        a, b = self.find(left), self.find(right)
        if a == b:
            return
        if self.size[a] < self.size[b]:
            a, b = b, a
        self.parent[b] = a
        self.size[a] += self.size[b]


def rows(path: Path):
    with gzip.open(path, "rt") as source:
        for number, line in enumerate(source, 1):
            row = json.loads(line)
            if row["judgement"] not in ("positive", "negative"):
                raise ValueError(f"Unexpected judgement on row {number}")
            yield number, row


def build_components(path: Path) -> Components:
    components = Components()
    for _, row in rows(path):
        for side in ("left", "right"):
            entity = row[side]
            identifier = entity["id"]
            for referent in entity["referents"]:
                components.union(identifier, referent)
        if row["judgement"] == "positive":
            components.union(row["left"]["id"], row["right"]["id"])
    return components


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pairs", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(f"Refusing to overwrite {args.out}")
    components = build_components(args.pairs)
    sizes = Counter(components.find(identifier) for identifier in components.parent)
    contradictions = Counter()
    for _, row in rows(args.pairs):
        if row["judgement"] == "negative" and components.find(row["left"]["id"]) == components.find(
            row["right"]["id"]
        ):
            contradictions[f"{row['left']['schema']}:{row['right']['schema']}"] += 1
    report = {
        "scope": "Identity graph from Pairs v1 IDs/referents/positive links; no model scores",
        "input_sha256": {"pairs_json_gz": sha256(args.pairs)},
        "script_sha256": sha256(Path(__file__)),
        "node_count": len(components.parent),
        "component_count": len(sizes),
        "largest_component_nodes": max(sizes.values()),
        "negative_edges_within_positive_component": sum(contradictions.values()),
        "negative_contradictions_by_schema": dict(sorted(contradictions.items())),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {args.out}: {len(sizes)} components")


if __name__ == "__main__":
    main()

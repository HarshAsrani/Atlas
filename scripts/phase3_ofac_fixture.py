"""Check pinned OpenSanctions name-only OFAC scorer against its public fixture.

Needs nomenklatura 4.17.4 in an isolated environment and the fixture CSV from
the pinned upstream checkout. No Atlas names or score files are used.
"""

import argparse
import csv
import hashlib
import json
import time
from importlib.metadata import version
from pathlib import Path

UPSTREAM_REVISION = "a9138bb9c1300c38efbbef326555099e301b561a"
NOMENKLATURA_VERSION = "4.17.4"
SCORER_SHA256 = "db6c64b6971fb529a8dc9ff6416bffa3297d9bddb353d9cf9b7ee8aadb9d6f7b"
FIXTURE_SHA256 = "51db29d10b7c1b783ae9ba3eae910f312fd7fccac225dd89b3b538ae2c6df498"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("data/results/phase3_ofac_fixture.json"))
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(f"Refusing to overwrite {args.out}")
    try:
        from nomenklatura.matching.name_based import ofac
    except ImportError as error:
        raise SystemExit(
            "Install nomenklatura==4.17.4 and its native dependencies first"
        ) from error
    if (
        version("nomenklatura") != NOMENKLATURA_VERSION
        or sha256(Path(ofac.__file__)) != SCORER_SHA256
    ):
        raise ValueError("Installed OpenSanctions scorer differs from the pinned source")
    fixture_hash = sha256(args.fixture)
    if fixture_hash != FIXTURE_SHA256:
        raise ValueError("Fixture CSV differs from the pinned upstream file")

    with args.fixture.open(newline="") as source:
        rows = list(csv.DictReader(source))
    started = time.perf_counter()
    errors = []
    positive_deltas = []
    negative_below_80 = 0
    for row in rows:
        score = max(
            ofac._whole_string_score(row["query_name"], row["result_name"]),
            ofac._per_token_score(row["query_name"], row["result_name"]),
        )
        expected = int(row["ofac_score"])
        if expected >= 0:
            positive_deltas.append(abs(round(100 * score) - expected))
        else:
            negative_below_80 += score < 0.8
        if not 0 <= score <= 1:
            errors.append(row["query_name"])
    report = {
        "scope": "Upstream public fixture only; no Atlas dev/test score",
        "nomenklatura_revision": UPSTREAM_REVISION,
        "nomenklatura_version": NOMENKLATURA_VERSION,
        "scorer_source_sha256": SCORER_SHA256,
        "fixture_sha256": fixture_hash,
        "pairs": len(rows),
        "positive_within_five_points": sum(delta <= 5 for delta in positive_deltas),
        "positive_total": len(positive_deltas),
        "positive_mean_absolute_delta": sum(positive_deltas) / len(positive_deltas),
        "negative_below_80": negative_below_80,
        "negative_total": len(rows) - len(positive_deltas),
        "seconds": time.perf_counter() - started,
        "invalid_scores": errors,
    }
    report["passes_upstream_bars"] = (
        not errors
        and report["positive_within_five_points"] / len(positive_deltas) >= 0.9
        and report["positive_mean_absolute_delta"] <= 2
        and negative_below_80 >= report["negative_total"] - 1
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {args.out}; passes_upstream_bars={report['passes_upstream_bars']}")


if __name__ == "__main__":
    main()

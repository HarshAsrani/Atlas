"""Verify historical supplemental inputs without replacing current configuration files."""

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FROZEN_CONFIGS = {
    "Makefile": "provenance/Makefile.frozen",
    "pyproject.toml": "provenance/pyproject.toml.frozen",
}


def verify(
    root: Path, expected: dict[str, str], allow_missing_models: bool = False
) -> tuple[int, int]:
    checked = skipped = 0
    problems = []
    for name, wanted in expected.items():
        path = root / FROZEN_CONFIGS.get(name, name)
        if not path.is_file():
            if allow_missing_models and name.startswith("models/"):
                skipped += 1
            else:
                problems.append(f"missing: {name}")
            continue
        with path.open("rb") as source:
            digest = hashlib.sha256()
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
            actual = digest.hexdigest()
        if actual != wanted:
            problems.append(f"hash mismatch: {name}")
        checked += 1
    if problems:
        raise ValueError("Frozen input verification failed: " + ", ".join(problems))
    return checked, skipped


def verify_reports(root: Path) -> int:
    original = json.loads((root / "data/results/test_run_manifest.json").read_text())
    score = json.loads(
        (root / "data/results/supplemental_challengers/score_manifest.json").read_text()
    )
    report = json.loads(
        (root / "data/results/supplemental_challengers/test_report.json").read_text()
    )
    diagnostic = json.loads(
        (root / "data/results/phase3_opensanctions_f1_diagnostic.json").read_text()
    )
    groups = [
        original["artifact_sha256"],
        score["original_score_sha256"],
        score["supplemental_file_sha256"],
        {"data/results/supplemental_challengers/freeze.json": score["freeze_sha256"]},
        {
            "data/results/supplemental_challengers/audit_lock_manifest.json": report[
                "audit_lock_manifest_sha256"
            ],
            "data/results/supplemental_challengers/score_manifest.json": report[
                "score_manifest_sha256"
            ],
        },
        {"provenance/opensanctions_f1_20261114.py.txt": diagnostic["script_sha256"]},
    ]
    return sum(verify(root, group)[0] for group in groups)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-missing-models", action="store_true")
    args = parser.parse_args()
    manifest = ROOT / "data/results/supplemental_challengers/freeze.json"
    checked, skipped = verify(
        ROOT, json.loads(manifest.read_text())["sha256"], args.allow_missing_models
    )
    print(f"Verified {checked} frozen inputs; {skipped} missing model files skipped.")
    print("Historical Makefile and pyproject.toml were checked from provenance/.")
    print(f"Verified {verify_reports(ROOT)} result and diagnostic-source references.")


if __name__ == "__main__":
    main()

"""Freeze or verify the inputs for the one supplemental challenger test pass."""

import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FREEZE = ROOT / "data/results/supplemental_challengers/freeze.json"
ORIGINAL_SYSTEMS = (
    "jw_norm",
    "encoder_norm",
    "qwen35_2b",
    "gpt6_luna",
    "f0w25_norm",
    "f1w25_norm",
    "f2w25_norm",
)
MMBERT_SYSTEMS = tuple(f"mmbert_base_f{s}w25_norm" for s in range(3))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def source_paths() -> list[Path]:
    fixed = [
        "Makefile",
        "pyproject.toml",
        "data/raw/treasury/sdn_enhanced.xml",
        "data/results/qwen_base_reference.json",
        "data/results/mmbert_challenger/dev_mmbert_summary.json",
        "data/results/qwen_d028_1epoch/dev_judge_sft_compare.json",
        "data/results/qwen_d028_3epoch/dev_judge_sft_compare.json",
        "data/audit/test_panel_labels.csv",
        "data/results/test_candidates.csv",
        *(f"data/pairs/test_{part}.csv" for part in ("recall", "attacked", "panel")),
        *(f"data/results/test_scores_{s}.csv" for s in ORIGINAL_SYSTEMS),
        *(
            f"scripts/{s}.py"
            for s in (
                "make_candidates",
                "score_fusion",
                "score_judge",
                "modal_supplemental_challengers",
                "supplemental_freeze",
                "make_supplemental_audit",
                "lock_supplemental_audit",
                "report_supplemental_challengers",
            )
        ),
    ]
    model_dirs = [
        ROOT / "models/enc_f0",
        *(ROOT / f"models/mmbert_base_f{s}" for s in range(3)),
        ROOT / "models/judge_sft",
        ROOT / "models/judge_sft_3epoch_seed0",
    ]
    paths = [ROOT / p for p in fixed]
    paths += sorted((ROOT / "src/atlas").rglob("*.py"))
    paths += [p for folder in model_dirs for p in sorted(folder.rglob("*")) if p.is_file()]
    return sorted(set(paths))


def checksums() -> dict[str, str]:
    paths = source_paths()
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        raise FileNotFoundError(f"Missing freeze inputs: {missing}")
    return {str(p.relative_to(ROOT)): sha256(p) for p in paths}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check", action="store_true", help="verify the saved freeze without writing"
    )
    args = parser.parse_args()
    if args.check:
        frozen = json.loads(FREEZE.read_text())
        current = checksums()
        if current != frozen["sha256"]:
            changed = sorted(
                set(current) ^ set(frozen["sha256"])
                | {
                    p
                    for p in current.keys() & frozen["sha256"].keys()
                    if current[p] != frozen["sha256"][p]
                }
            )
            raise SystemExit(f"Supplemental freeze mismatch: {changed}")
        print(f"Verified {len(current)} frozen inputs: {FREEZE}")
        return
    if FREEZE.exists():
        raise SystemExit(f"Refusing to overwrite {FREEZE}")
    pin = json.loads((ROOT / "data/results/qwen_base_reference.json").read_text())
    revision = pin["revision"]
    if pin["tokenizer_revision"] != revision or len(revision) != 40:
        raise SystemExit("Qwen model/tokenizer pin is invalid")
    freeze = {
        "purpose": "One supplemental test pass; original Gate 3 remains frozen",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "git_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "selection_basis": (
            "D-031 corrected-high dev results; D-032 Qwen reference; "
            "owner included both epoch controls"
        ),
        "mmbert_systems": list(MMBERT_SYSTEMS),
        "mmbert_recipe": (
            "three saved five-epoch checkpoints; "
            "whole-list normalized cosine/token-set fusion w=0.25"
        ),
        "qwen_systems": ["qwen_sft_1epoch_d028top5", "qwen_sft_3epoch_d028top5"],
        "qwen_candidate_recipe": "frozen enc_f0 normalized/casefolded top-5 shortlist",
        "qwen_revision": revision,
        "original_pool_systems": list(ORIGINAL_SYSTEMS),
        "audit_rule": (
            "pool original and supplemental 1%-FPR threshold hits; "
            "exclude original reviewed negatives; owner labels new blind rows before metrics"
        ),
        "sha256": checksums(),
    }
    FREEZE.parent.mkdir(parents=True, exist_ok=True)
    FREEZE.write_text(json.dumps(freeze, indent=2, sort_keys=True) + "\n")
    print(f"Frozen {len(freeze['sha256'])} inputs: {FREEZE}")


if __name__ == "__main__":
    main()

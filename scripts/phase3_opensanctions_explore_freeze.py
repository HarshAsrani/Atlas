"""Lock the exploratory methods, inputs, models, and analysis before scoring."""

import json
from pathlib import Path

from scripts.phase3_opensanctions_pair_scores import METHODS, ROOT, sha256

OUT = ROOT / "data/results/phase3_opensanctions_exploratory_run_manifest.json"
FILES = (
    "data/private/opensanctions_pairs_exploratory_split.json",
    "data/private/opensanctions_pairs_exploratory_inputs.csv",
    "data/results/phase3_opensanctions_exploratory_split_manifest.json",
    "data/results/phase3_opensanctions_exploratory_inputs_manifest.json",
    "data/results/phase3_opensanctions_pairs_candidate_selection.json",
    "data/results/qwen_base_reference.json",
    "src/atlas/encoder.py",
    "src/atlas/judge.py",
    "src/atlas/seeds.py",
    "scripts/phase3_opensanctions_pair_scores.py",
    "scripts/phase3_opensanctions_explore_report.py",
    "scripts/phase3_opensanctions_explore_freeze.py",
    "scripts/modal_phase3_opensanctions_explore.py",
)
MODELS = ("enc_f0", "mmbert_base_f0", "judge_sft", "judge_sft_3epoch_seed0")
IMAGE_PACKAGES = (
    "torch==2.14.1",
    "transformers==5.20.2",
    "peft==0.21.2",
    "rapidfuzz==3.14.6",
    "flash-linear-attention",
)


def file_hashes(root: Path = ROOT) -> dict[str, str]:
    paths = [root / relative for relative in FILES]
    for name in MODELS:
        directory = root / "models" / name
        paths.extend(path for path in sorted(directory.iterdir()) if path.is_file())
    return {str(path.relative_to(root)): sha256(path) for path in paths}


def verify(freeze: dict, root: Path = ROOT) -> None:
    if tuple(freeze["methods"]) != METHODS or freeze["file_sha256"] != file_hashes(root):
        raise ValueError("Exploratory method, input, model, or code changed after freeze")


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUT}")
    input_manifest = json.loads((ROOT / FILES[3]).read_text())
    split_manifest = json.loads((ROOT / FILES[2]).read_text())
    if (
        input_manifest["pair_count"] != 2000
        or split_manifest["exploratory_count"] != 2000
        or split_manifest["sealed_holdout_count"] != 6000
        or input_manifest["private_caption_csv_sha256"]
        != sha256(ROOT / "data/private/opensanctions_pairs_exploratory_inputs.csv")
        or split_manifest["private_split_sha256"]
        != sha256(ROOT / "data/private/opensanctions_pairs_exploratory_split.json")
    ):
        raise ValueError("The score-blind split or input CSV changed")
    freeze = {
        "status": "pre_score_exploratory_lock",
        "scope": "Raw OpenSanctions Pairs v1 label agreement; 6,000 pairs sealed",
        "methods": METHODS,
        "image_packages": IMAGE_PACKAGES,
        "qwen_score_rule": "Yes-minus-No logit, bfloat16 hidden, float32 head, batch 16",
        "encoder_score_rule": "mean-pool L2-normalized pair cosine, float32, max 48 tokens",
        "metrics": (
            "Tie-aware AUROC by person/organization, 2,000 paired allocation-group "
            "bootstraps, seed 20261111; source cohorts with >=25 positives and negatives"
        ),
        "file_sha256": file_hashes(),
    }
    verify(freeze)
    OUT.write_text(json.dumps(freeze, indent=2, sort_keys=True) + "\n")
    print(f"Locked {len(METHODS)} methods and {len(freeze['file_sha256'])} file hashes")


if __name__ == "__main__":
    main()

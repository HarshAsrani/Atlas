"""Regenerate all deterministic dev reports from saved mmBERT and Qwen scores."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--function-call-id", help="Modal call ID to include in run manifests")
args = p.parse_args()

mm_results = Path("data/results/mmbert_challenger")
qwen_results = Path("data/results/qwen_sft_3epoch")
qwen_one = Path("data/results/qwen_d028_1epoch")
qwen_three = Path("data/results/qwen_d028_3epoch")
frozen_fusion = Path("data/results/dev_scores_f0w25_norm.csv")
code_files = [
    Path("scripts/modal_model_challengers.py"),
    Path("scripts/report_model_challengers.py"),
    Path("scripts/train_encoder.py"),
    Path("scripts/train_judge_sft.py"),
    Path("scripts/score_systems.py"),
    Path("scripts/score_fusion.py"),
    Path("scripts/score_judge.py"),
    Path("scripts/make_candidates.py"),
    Path("scripts/compare_judge_sft.py"),
    Path("scripts/compare_judge_sft_seeds.py"),
    Path("scripts/compare_arms.py"),
    Path("scripts/fragility_smoke.py"),
    Path("scripts/report_baselines.py"),
    Path("scripts/seed_summary.py"),
    Path("src/atlas/encoder.py"),
    Path("src/atlas/judge.py"),
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


required = [
    mm_results / "dev_scores_mmbert_base_pretrained.csv",
    mm_results / "dev_scores_mmbert_base_pretrained_norm.csv",
    *(
        mm_results / f"dev_scores_mmbert_base_f{seed}{suffix}.csv"
        for seed in range(3)
        for suffix in ("", "_norm", "w00_norm", "w25_norm")
    ),
    *(Path("models") / f"mmbert_base_f{seed}/train_log.json" for seed in range(3)),
    qwen_one / "dev_candidates.csv",
    qwen_one / "dev_scores_qwen35_2b.csv",
    qwen_one / "dev_scores_qwen35_2b_sft.csv",
    qwen_one / "dev_judge_qwen35_2b_pairs.csv",
    qwen_one / "dev_judge_qwen35_2b_sft_pairs.csv",
    qwen_three / "dev_scores_qwen35_2b_sft.csv",
    qwen_three / "dev_judge_qwen35_2b_sft_pairs.csv",
    Path("data/results/judge_sft_runs/caseb_label_only_seed0/run.json"),
    Path("data/results/judge_sft_runs/caseb_label_only_3epoch_seed0/run.json"),
    qwen_results / "encoder_v1/dev_judge_qwen35_2b_sft_pairs.csv",
    frozen_fusion,
]
missing = [str(path) for path in required if not path.is_file()]
if missing:
    raise FileNotFoundError(f"Challenger scores are not complete: {missing}")

one_epoch_run = json.loads(
    Path("data/results/judge_sft_runs/caseb_label_only_seed0/run.json").read_text()
)
three_epoch_run = json.loads(
    Path("data/results/judge_sft_runs/caseb_label_only_3epoch_seed0/run.json").read_text()
)
if (
    three_epoch_run["seed"] != one_epoch_run["seed"]
    or three_epoch_run["epochs"] != 3
    or three_epoch_run["train_triplets_sha256"] != one_epoch_run["train_triplets_sha256"]
    or three_epoch_run["sampled_entities"] != one_epoch_run["sampled_entities"]
):
    raise RuntimeError("The Qwen epoch comparison does not use the same seed-0 training sample")


def preserve_copy(source: Path, destination: Path) -> None:
    if destination.exists():
        if destination.read_bytes() != source.read_bytes():
            raise RuntimeError(f"Derived input differs from its frozen source: {destination}")
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


preserve_copy(qwen_one / "dev_candidates.csv", qwen_three / "dev_candidates.csv")
preserve_copy(frozen_fusion, mm_results / frozen_fusion.name)
for filename in (
    "dev_judge_qwen35_2b_env.json",
    "dev_judge_qwen35_2b_pairs.csv",
    "dev_scores_qwen35_2b.csv",
):
    preserve_copy(qwen_one / filename, qwen_three / filename)
for result_dir in (qwen_one, qwen_three):
    preserve_copy(frozen_fusion, result_dir / frozen_fusion.name)
    subprocess.run(
        [
            sys.executable,
            "scripts/compare_judge_sft.py",
            "--tag",
            "dev",
            "--panel-labels",
            "data/audit/dev_panel_labels.csv",
            "--pairs-dir",
            "data/pairs",
            "--results-dir",
            str(result_dir),
        ],
        check=True,
    )

subprocess.run(
    [
        sys.executable,
        "scripts/compare_judge_sft_seeds.py",
        "--sft",
        "sft_1epoch_seed0=data/results/dev_judge_qwen35_2b_sft_pairs.csv",
        "--sft",
        f"sft_3epoch_seed0={qwen_results / 'encoder_v1/dev_judge_qwen35_2b_sft_pairs.csv'}",
        "--out",
        str(qwen_results / "dev_qwen_epoch_compare.json"),
        "--force",
    ],
    check=True,
)

report_options = (
    [],
    ["--panel-labels", "data/audit/dev_panel_labels.csv", "--drop", "high"],
    ["--panel-labels", "data/audit/dev_panel_labels.csv", "--drop", "all"],
)
for extra in report_options:
    subprocess.run(
        [
            sys.executable,
            "scripts/report_baselines.py",
            "--tag",
            "dev",
            "--results-dir",
            str(mm_results),
            *extra,
        ],
        check=True,
    )

mm_seed_compares = []
for seed in range(3):
    compare_name = f"mmbert_f{seed}_compare"
    subprocess.run(
        [
            sys.executable,
            "scripts/compare_arms.py",
            "--tag",
            "dev",
            "--baseline",
            "f0w25_norm",
            "--arms",
            f"mmbert_base_f{seed}w25_norm",
            "--panel-labels",
            "data/audit/dev_panel_labels.csv",
            "--results-dir",
            str(mm_results),
            "--out-name",
            compare_name,
        ],
        check=True,
    )
    mm_seed_compares.append(json.loads((mm_results / f"dev_{compare_name}.json").read_text()))

mm_combined = {
    "baseline": "f0w25_norm",
    "fpr": mm_seed_compares[0]["fpr"],
    "boot": mm_seed_compares[0]["boot"],
    "arms": {
        arm: details for result in mm_seed_compares for arm, details in result["arms"].items()
    },
    "selected": None,
    "selection_note": "Three training seeds are reported as replications; none is selected.",
}
mm_compare = mm_results / "dev_mmbert_compare.json"
mm_compare.write_text(json.dumps(mm_combined, indent=2, sort_keys=True) + "\n")
subprocess.run(
    [
        sys.executable,
        "scripts/seed_summary.py",
        "--tag",
        "dev",
        "--compare-name",
        "mmbert_compare",
        "--models",
        ",".join(f"models/mmbert_base_f{seed}" for seed in range(3)),
        "--results-dir",
        str(mm_results),
        "--out-name",
        "mmbert_summary",
    ],
    check=True,
)

for seed in range(3):
    subprocess.run(
        [
            sys.executable,
            "scripts/fragility_smoke.py",
            "--system",
            f"mmbert_base_f{seed}w25_norm",
            "--results-dir",
            str(mm_results),
            "--out",
            str(mm_results / f"dev_fragility_f{seed}.json"),
            "--force",
        ],
        check=True,
    )

mm_manifest = mm_results / "run_manifest.json"
mm_manifest.write_text(
    json.dumps(
        {
            "status": "dev_scored",
            "model": "jhu-clsp/mmBERT-base",
            "seeds": [0, 1, 2],
            "recipe": "D-028 A2 triplets/settings; 5 epochs, batch 32, lr 2e-5, max_len 48",
            "fusion_weights": [0.0, 0.25],
            "triplets_sha256": {
                str(Path("data/train") / f"triplets_f{seed}.csv"): sha256(
                    Path("data/train") / f"triplets_f{seed}.csv"
                )
                for seed in range(3)
            },
            "training_logs_sha256": {
                str(Path("models") / f"mmbert_base_f{seed}/train_log.json"): sha256(
                    Path("models") / f"mmbert_base_f{seed}/train_log.json"
                )
                for seed in range(3)
            },
            "model_weight_sha256": {
                str(Path("models") / f"mmbert_base_f{seed}/train_log.json"): json.loads(
                    (Path("models") / f"mmbert_base_f{seed}/train_log.json").read_text()
                )["weights_sha256"]
                for seed in range(3)
            },
            "base_revisions": {
                str(Path("models") / f"mmbert_base_f{seed}/train_log.json"): json.loads(
                    (Path("models") / f"mmbert_base_f{seed}/train_log.json").read_text()
                ).get("base_revision")
                for seed in range(3)
            },
            "reproduction_source_sha256": {str(path): sha256(path) for path in code_files},
            "source_snapshot_note": (
                "The active Modal call began before local runner safety/path edits and before "
                "base_revision metadata was added. These edits do not change training."
            ),
            "score_files_sha256": {
                str(path): sha256(path) for path in sorted(mm_results.glob("dev_scores_*.csv"))
            },
            "derived_reports_sha256": {
                str(path): sha256(path)
                for path in sorted(
                    list(mm_results.glob("dev_baselines*.json"))
                    + list(mm_results.glob("dev_fragility*.json"))
                    + list(mm_results.glob("dev_mmbert_*.json"))
                )
            },
            "test_scoring": False,
            "function_call_id": args.function_call_id,
        },
        indent=2,
    )
    + "\n"
)
qwen_manifest = qwen_results / "run_manifest.json"
qwen_manifest.write_text(
    json.dumps(
        {
            "status": "dev_scored",
            "model": "Qwen/Qwen3.5-2B",
            "seed": 0,
            "epochs": 3,
            "training_data": "same seed-0 2,500-entity sample as frozen D-030 one-epoch run",
            "D-028_list": (
                "encoder f0 top 5; compare zero-shot, one-epoch SFT, three-epoch SFT, "
                "and f0w25_norm"
            ),
            "encoder_v1_list": "one-epoch versus three-epoch seed 0; top-1/3/5 analysis",
            "train_run_sha256": sha256(
                Path("data/results/judge_sft_runs/caseb_label_only_3epoch_seed0/run.json")
            ),
            "base_revision": three_epoch_run.get("base_revision"),
            "tokenizer_revision": three_epoch_run.get("tokenizer_revision"),
            "adapter_sha256": three_epoch_run["adapter_sha256"],
            "reproduction_source_sha256": {str(path): sha256(path) for path in code_files},
            "source_snapshot_note": (
                "The active Modal call began before local runner safety/path edits and before "
                "base_revision/tokenizer_revision metadata was added. The recipe is unchanged."
            ),
            "score_files_sha256": {
                str(path): sha256(path)
                for path in sorted(
                    list(qwen_one.glob("dev_*.csv"))
                    + list(qwen_three.glob("dev_*.csv"))
                    + list(qwen_results.rglob("dev_*.csv"))
                )
            },
            "derived_reports_sha256": {
                str(path): sha256(path)
                for path in sorted(
                    list(qwen_one.glob("dev_judge_sft_compare.json"))
                    + list(qwen_three.glob("dev_judge_sft_compare.json"))
                    + list(qwen_results.rglob("dev_qwen_epoch_compare.json"))
                )
            },
            "test_scoring": False,
            "function_call_id": args.function_call_id,
        },
        indent=2,
    )
    + "\n"
)
Path("data/results/model_challengers_dev_manifest.json").write_text(
    json.dumps(
        {
            "status": "dev_scored",
            "mmbert": str(mm_manifest),
            "mmbert_manifest_sha256": sha256(mm_manifest),
            "qwen": str(qwen_manifest),
            "qwen_manifest_sha256": sha256(qwen_manifest),
            "input_files_sha256": {
                str(path): sha256(path)
                for path in (
                    Path("data/raw/treasury/sdn_enhanced.xml"),
                    Path("data/pairs/dev_recall.csv"),
                    Path("data/pairs/dev_attacked.csv"),
                    Path("data/pairs/dev_panel.csv"),
                    Path("data/audit/dev_panel_labels.csv"),
                    Path("data/train/triplets_a2.csv"),
                    Path("data/results/dev_candidates.csv"),
                    Path("data/results/dev_final_summary.json"),
                    Path("models/enc_f0/train_log.json"),
                    Path("models/encoder_v1/train_log.json"),
                    Path("data/results/judge_sft_runs/caseb_label_only_seed0/run.json"),
                )
            },
            "test_scoring": False,
            "function_call_id": args.function_call_id,
        },
        indent=2,
    )
    + "\n"
)
print("Wrote deterministic mmBERT and Qwen dev reports from saved score files.")

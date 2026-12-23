# Reproducing Atlas

Atlas has three distinct reproducibility claims: deterministic development-data regeneration, verification of saved test results, and model inference with the original weights. A clean clone can run the first two without rerunning a held-out scorer; inference additionally requires the exact unpublished model artifacts.

## Setup

```sh
git lfs pull
python3 -m venv .venv
source .venv/bin/activate
make install
make check
```

The XML must be the actual Git LFS object, not its pointer. The 2026-10-15 OFAC enhanced XML snapshot has SHA-256 `50eab89b83c0c9dc2e8344792562f77bfe69c88a212b571d7ce43443de456fe1`. The CI configuration uses Python 3.12; the most recent local checks used Python 3.14.7. RapidFuzz is pinned to the verified 3.14.6 release; other dependencies are not fully locked, so exact regeneration still needs a compatible environment and the comparisons below.

## Development artifacts

```sh
make verify
```

This creates a temporary directory, rebuilds the split, development pairs and attacks, and four full-list string-matcher score files, then compares all ten artifacts byte-for-byte with the saved versions. It reads the OFAC snapshot and takes several minutes; it neither calls a remote service nor scores held-out test data. Every comparison must pass.

## Frozen inputs and reports

```sh
# Complete check, after restoring the matching model files:
make verify-freeze

# Check everything available in a fresh clone; explicitly report absent models:
python -m scripts.verify_freeze --allow-missing-models
```

This verifies hashes in the supplemental input freeze, 54 original/supplemental artifact references, and the historical F1 diagnostic source. A partial check does not verify absent model files or permit a claim that inference was reproduced. The historical `Makefile` and `pyproject.toml` are checked using their exact preserved copies under `provenance/`: the current Makefile was streamlined for release, and the Python configuration gained a pytest import-path fix and a release dependency pin after the freeze. These substitutions verify the historical inputs, not the current configurations.

The original test record is `data/results/test_run_manifest.json` and `data/results/test_final_summary.json`. The separate challenger freeze, score manifest, audit lock, and report live in `data/results/supplemental_challengers/`. Keep the original and supplemental scorers and their inputs closed; do not overwrite the recorded scores, audits, or manifests. Reanalysis should use copies of the saved scores and locked labels.

## Models and inference

The three D-028 checkpoints, three mmBERT checkpoints, and two Qwen LoRA adapters are Git-ignored. Their 42 files and hashes are listed in `data/results/release_model_artifact_manifest.json`. Once the artifacts have been approved, hosted, and restored to the original `models/` paths, run `make verify-freeze` again with no skipped files. The local [Hugging Face guide](huggingface/README.md) explains how the candidate packages are staged. The original Qwen training-base revision and four historical dev-source hashes were not recoverable; publishing weights does not remove those limitations.

To restore from the four locally staged Hub candidates into a fresh clone, set `ATLAS_HF_STAGING` to the absolute path of `huggingface-release`, then run:

```sh
(
  set -eu
  for item in d028/enc_f0 d028/enc_f1 d028/enc_f2 \
    mmbert/mmbert_base_f0 mmbert/mmbert_base_f1 mmbert/mmbert_base_f2 \
    qwen/judge_sft qwen/judge_sft_3epoch_seed0; do
    test ! -e "models/${item#*/}" || { echo "Model already exists: $item" >&2; exit 1; }
  done
  mkdir -p models
  for item in d028/enc_f0 d028/enc_f1 d028/enc_f2 \
    mmbert/mmbert_base_f0 mmbert/mmbert_base_f1 mmbert/mmbert_base_f2 \
    qwen/judge_sft qwen/judge_sft_3epoch_seed0; do
    cp -R "$ATLAS_HF_STAGING/$item" "models/${item#*/}"
  done
)
make verify-freeze
```

For local model inference, install the optional model dependencies with `python -m pip install -e '.[encoder,judge-train]'`. PyTorch 2.14.1 and Transformers 5.20.2 are pinned to the recorded model runtime; platform-specific PyTorch builds and GPU kernels may still differ. GPU training and remote inference depend on hardware and service configuration, so byte-identical inference is not guaranteed. The evaluation threshold is a benchmark operating point, not a deployment recommendation.

## Research endpoint

The recorded Modal endpoint used D-028 for active decisions and Qwen only in shadow. If an authenticated deployment is available, export `ATLAS_ENDPOINT_URL` in your shell, set `MODAL_PROXY_TOKEN_ID` and `MODAL_PROXY_TOKEN_SECRET` in your environment or ignored `.env`, then run `make demo`. This can incur remote charges. Never commit credentials. The saved warm study and partial cold attempts are in `data/results/phase3_endpoint_*`; see the [white paper](WHITE_PAPER.md) for their interpretation.

## Historical record

The previous experiment commands, dated weekly notes, decision log, and release drafts are preserved on the local `codex/research-archive` branch. Push that branch separately if others should access it. A retired OpenSanctions CSV remains in older Git history under CC BY-NC terms; it was used for a one-time source check and is not the current OFAC benchmark. Review the Git history and its attribution before making the repository public.

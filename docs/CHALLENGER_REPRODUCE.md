# Reproduce the mmBERT and Qwen challenger experiments

These are exploratory challengers to the frozen D-028 encoder. They do not change `models/enc_f*`, D-028 scores, or the original Gate 3 manifest. The dev run, separately authorized supplemental test scoring, owner blind review, audit lock, and predetermined report are complete. See [the supplemental analysis](week7/SUPPLEMENTAL_CHALLENGERS.md).

## Historical dev run in a fresh workspace

From the repository root, create a Python environment, retrieve the Git LFS XML, and install the local reporting and Modal tools:

```sh
python3 -m venv .venv
source .venv/bin/activate
git lfs pull
make install-challengers
```

Modal credentials must be configured, and the Modal secret named `huggingface` must be available to the app. The secret is used only for Hugging Face model downloads; no API judge is called.

With the required local checkpoint/adapter weights present, run both experiments in one Modal submission in a fresh workspace:

```sh
make challengers-dev
```

The target compresses the 105 MB XML to `/tmp/atlas_sdn_enhanced.xml.gz` before upload. It uploads only the dev panels, train triplets, encoder/SFT artifacts, code, and compressed XML. It does not upload test pairs or run a test scorer.

The launcher writes a call ID to `data/results/model_challengers.call.json` while the remote job runs. If the local terminal disconnects before result download, resume that same call without starting another job:

```sh
make challengers-dev CALL_ID=fc-...
```

The launcher refuses to start a new run over existing local outputs. If downloading was interrupted, passing the same call ID resumes that run and atomically restores its files from the Modal volume. The named volume `atlas-model-challengers` retains remote artifacts; do not start a second run into it until the first call has finished and its output has been archived.

## mmBERT: full encoder fine-tuning

This is standard full-parameter bi-encoder fine-tuning using `src/atlas/encoder.py` and `scripts/train_encoder.py`: mean-pool token states, L2-normalize, and train with the existing contrastive loss over each batch's positives and hard negatives. It is not LoRA training and is not a new A0/A1/A2/A3 arm.

The three training inputs are the frozen D-028 A2 triplet files. The current challenger changes D-028's two-epoch setting to five epochs; all other training settings remain batch 32, learning rate `2e-5`, max length 48, seeds 0/1/2, and half-precision saved checkpoints. Thus it is a new five-epoch challenger using D-028 data, while D-028 itself remains frozen at two epochs.

The run scores the pretrained `jhu-clsp/mmBERT-base` baseline and each fine-tuned seed on the full dev list, both raw and normalized. It also calculates whole-list token-set fusion at weights 0 and 0.25; weight 0 is checked against the encoder's normalized scores. Reports include original, corrected-high, and corrected-all negative panels, attack-by-attack results, and phonetic/flooding fragility summaries. Each seed is paired against the frozen D-028 `f0w25_norm` on the corrected-high gate panel; `dev_mmbert_summary.json` reports the mean, sample SD, and range across seeds. The seed systems are treated as replications, and the report does not select a best seed.

The triplet hashes recorded in `data/results/dev_final_summary.json` are:

| Seed | Triplet file | SHA-256 |
|---:|---|---|
| 0 | `data/train/triplets_f0.csv` | `ab58f675df880280344cb26c9271ebc45438735a2ac874afb7887fb9e91fa106` |
| 1 | `data/train/triplets_f1.csv` | `be76d799f473231cdeb232a144ddb5426761e9e322cb2206218ec4f878b1a785` |
| 2 | `data/train/triplets_f2.csv` | `c360e3f613b42528db7c0e0e2baf9e97890acbc81212479be1cc60b93b1e1f51` |

The newly trained weights and complete settings are saved under `models/mmbert_base_f0`, `models/mmbert_base_f1`, and `models/mmbert_base_f2`. Do not replace the frozen `models/enc_f*` checkpoints.
Training is seeded, but GPU kernels may not produce bit-identical weights on a different GPU/software stack; the saved checkpoint and training-log hashes are the canonical artifacts from this run.

The individual training command used for each seed is:

```sh
python scripts/train_encoder.py \
  --triplets data/train/triplets_f0.csv \
  --base jhu-clsp/mmBERT-base \
  --out models/mmbert_base_f0 \
  --epochs 5 --batch 32 --lr 2e-5 --max-len 48 --seed 0 --half
```

Use the matching `triplets_f1.csv`/`triplets_f2.csv`, output directory, and `--seed 1`/`--seed 2` for the other seeds. These commands require a CUDA GPU for practical runtime; the combined Make target runs them on Modal.

## Qwen: matched one-epoch and three-epoch SFT

Qwen uses label-only LoRA SFT, not full-model fine-tuning. The existing D-030 one-epoch adapter is preserved. The challenger trains a separate seed-0 adapter for three epochs using the same 2,500 sampled entities and 5,000 balanced Yes/No pairs as D-030. The triplet SHA-256 is `ab58f675df880280344cb26c9271ebc45438735a2ac874afb7887fb9e91fa106`; the run log also records the sampled entity IDs.

The remaining settings match D-030: `Qwen/Qwen3.5-2B`, LoRA rank 8, alpha 16, dropout 0.05, `all-linear`, effective batch 8, max length 256, AdamW, learning rate `2e-4`, and 5% linear warmup. The learning-rate schedule spans the selected epoch count. `scripts/train_judge_sft.py` still defaults to one epoch so the original D-030 command remains reproducible; the challenger runner passes `--epochs 3` explicitly.

Qwen is evaluated in two candidate contexts:

1. The existing `encoder_v1` top-5 list: compare saved one-epoch and new three-epoch pair scores at top-1, top-3, and top-5, with paired entity-cluster bootstrap intervals on original, corrected-high, and corrected-all dev panels.
2. A fresh dev top-5 list from frozen D-028 seed `enc_f0`: score zero-shot Qwen, the one-epoch adapter, and the three-epoch adapter on exactly that list. Compare each to `f0w25_norm` on the same dev panels and by attack. The D-028 encoder is a full-list system; this comparison is an end-to-end pipeline comparison, with the shortlist boundary recorded explicitly.

The one-epoch adapter and its run record stay at `models/judge_sft` and `data/results/judge_sft_runs/caseb_label_only_seed0`. The new adapter and record are written separately to `models/judge_sft_3epoch_seed0` and `data/results/judge_sft_runs/caseb_label_only_3epoch_seed0`.

The matching standalone training command is:

```sh
python scripts/train_judge_sft.py \
  --triplets data/train/triplets_a2.csv \
  --out data/results/judge_sft_runs/caseb_label_only_3epoch_seed0 \
  --seed 0 --epochs 3
```

This also needs CUDA. The standalone command writes `data/results/judge_sft_runs/caseb_label_only_3epoch_seed0/adapter/` and `run.json`; the combined Modal launcher copies the adapter separately to `models/judge_sft_3epoch_seed0/`. Point `score_judge.py --adapter` at the actual adapter directory. The trainer refuses an existing output directory; preserve the saved adapter and run record rather than training over them.

## Rebuild reports from saved scores

Once the Modal score files are present, regenerate all derived dev metrics on the local machine:

```sh
make challengers-report
```

This target uses no GPU, Modal job, API, or test data. It rewrites derived dev reports and run manifests in place, so do **not** run it over the recorded artifacts in this worktree. Reanalysis requires a separate copy of the repository and its saved score/model files. Raw score files and model weights are not rewritten by the target. The saved manifests hash the input panels and labels, triplets, score files, checkpoints/adapters, training logs, and a local source snapshot taken during reporting.

**Dev source limit:** four paths in that recorded source snapshot (`scripts/score_fusion.py`, `scripts/score_judge.py`, `scripts/compare_judge_sft.py`, and `src/atlas/judge.py`) differ from this worktree. Their recorded versions are not present in the current Git history, so the exact dev rescoring source cannot be restored from this checkout. The saved dev scores and model files still match their recorded hashes and support reanalysis, but the manifest must not be described as an exact archive of the Modal image. The active Modal call also began before the trainer gained optional Hugging Face revision fields; saved Qwen adapter records have null base/tokenizer revisions. An adapter hash does not identify the base Qwen weights. D-032 adopts the fixed model/tokenizer commit in `data/results/qwen_base_reference.json` for supplemental scoring, without claiming it was the historical training or dev revision. The mmBERT full checkpoints are saved locally and their weight hashes identify the evaluated models.

In the saved mmBERT run manifest, `model_weight_sha256` uses each `train_log.json` path as its key because that is where the value was read from. The value is the SHA-256 of the sibling `model.safetensors` file; all three values have been checked against those weight files. Do not interpret that field as the hash of the log itself (`training_logs_sha256` records those separately).

Key output locations:

| Output | Contents |
|---|---|
| `data/results/mmbert_challenger/` | pretrained and fine-tuned raw/normalized scores, fusion scores, three panel reports, per-seed paired comparisons, seed mean/SD/range, fragility reports, run manifest |
| `models/mmbert_base_f*/` | five-epoch model checkpoints and training logs |
| `data/results/qwen_d028_1epoch/` and `qwen_d028_3epoch/` | matched D-028 shortlist scores and paired comparisons to zero-shot Qwen and `f0w25_norm` |
| `models/judge_sft_3epoch_seed0/` | three-epoch LoRA adapter and tokenizer files |
| `data/results/judge_sft_runs/caseb_label_only_3epoch_seed0/run.json` | sampled entities, training settings, loss, versions, and adapter hashes |
| `data/results/qwen_sft_3epoch/` | encoder_v1 pair scores, one-vs-three-epoch top-k report, and run manifest |
| `data/results/model_challengers_dev_manifest.json` | combined dev run record |

## Supplemental Gate 3 pass

The owner authorized one supplemental test pass for the final frozen challenger systems. The original Gate 3 score files and manifest remain untouched. The selected systems and their checkpoint/score hashes are frozen in `data/results/supplemental_challengers/freeze.json`; the completed scoring call is recorded in `modal_call.json` beside it. Each challenger wrote to a separate supplemental output area. The 15 downloaded files and hashes are in `score_manifest.json`; `audit_manifest.json` records the 10 newly pooled blind rows. The owner reviewed and locked every new row before any supplemental test metric was computed. Do not tune or choose between challengers using the test results.

**Historical procedure:** the commands in this section document the completed pass; do not rerun its scorers or overwrite its artifacts. On 2026-12-20 the read-only freeze check matched 79 of 80 current inputs. The only mismatch, `pyproject.toml`, is the later CI change `c85c74e` adding pytest's `pythonpath`; the version immediately before that commit hashes to the frozen value. The exact recorded input is recoverable with `git show c85c74e^:pyproject.toml` in a scratch checkout. Do not change the freeze or replace the current CI configuration to hide this difference.

The selected supplemental systems are all three saved five-epoch mmBERT checkpoints with normalized whole-list fusion at `w=0.25`, and both saved Qwen adapters (one and three epochs) on a single frozen D-028 `enc_f0` top-five shortlist. The owner explicitly chose the one-epoch adapter as a matched test control. This is a pipeline comparison; the original Gate 3 headline remains the three-seed D-028 encoder. The adopted Qwen model and tokenizer commit is D-032's pin in `data/results/qwen_base_reference.json`; it is not a verified historical training revision.

From an environment with the `install-challengers` dependencies and Modal credentials, freeze the exact model, data, source-code, original score, and audit-label hashes before starting the run:

```sh
make challengers-test-freeze
make challengers-test
```

The first target writes `data/results/supplemental_challengers/freeze.json` once and refuses overwrite. The second verifies it, compresses the same XML snapshot, and starts one approved Modal submission. It uploads the three saved mmBERT checkpoints, frozen D-028 shortlist encoder, both saved Qwen adapters, the OFAC XML, and the three test input files. It calls no API and does not train. A CPU orchestration task launches three L4 mmBERT scorers plus one L4 candidate-list preparation task together. When the single D-028 top-five shortlist and pinned Qwen base snapshot are ready, it submits two L4 Qwen adapter scorers against the exact same shortlist. Peak requested GPU concurrency is five, within Modal Starter's published ten-GPU limit; actual starts depend on L4 capacity and workspace credits. In this call, the second Qwen scorer waited for capacity until the first completed. Each selected system is scored once into separate paths on the `atlas-supplemental-challengers-v2` volume, then downloaded into `data/results/supplemental_challengers/scores/`. The tasks have a four-hour timeout. If the local terminal disconnects, resume the same orchestration call using the ID in `data/results/supplemental_challengers/modal_call.json`:

```sh
make challengers-test CALL_ID=fc-...
```

The original `data/results/test_scores_*.csv`, `data/results/test_run_manifest.json`, and original audit files are never written by this target. A nonempty supplemental Modal volume prevents accidentally starting another pass. After download, recheck the 80 frozen inputs, verify score coverage, and pin the score hashes before opening a blind sheet:

```sh
python scripts/supplemental_freeze.py --check
make challengers-test-finalize
make challengers-test-audit
```

These commands write `score_manifest.json`, `data/audit/supplemental_test_pool_review_blind.csv`, `data/audit/supplemental_test_pool_key.csv`, a blank `data/audit/supplemental_test_owner_review.csv` template, and `audit_manifest.json`. The blind sheet contains the query, original and D-028 shortlists, and the winning mmBERT listed names, without system names or scores. It excludes the 447 rows already reviewed in the original pooled test audit. The owner must label every newly pooled row in the review template under the D-023 rubric; merge the fixed labels with the original fixed labels before any supplemental test metric is computed. The audit builder computes only the 1%-FPR thresholds needed to form the review pool; it does not report recall or model comparisons.

Review the blind sheet by `pool_id` without opening the key or score files. In the review template, enter `yes` or `no` for `same_entity`, `high` or `low` for `confidence`, and a short `reason` on every row. D-023's rubric treats a person's clear given-name change with the same surname as No, but a spelling/transliteration variant or truncation with the rest matching as Yes; for organizations, a shared core name differing only in filler/legal words is Yes, while an extra distinctive word or merged entities is No. Keep uncertainty as `low` confidence instead of guessing that the benchmark label is certain.

`data/audit/supplemental_test_label_draft.csv` contains separate model suggestions based only on the blind sheet; the accompanying `.md` explains the uncertainty. Neither is part of the fixed labels or the audit lock. The owner must inspect each row and write their own final values in the review template.

After the owner fills every `same_entity`, `confidence`, and `reason` field in the separate review template, lock the combined labels and run the predetermined analysis:

```sh
make challengers-test-lock
make challengers-test-report
```

The lock target rejects missing labels or changed audit inputs. The report target rejects changed score or label hashes, computes the original, corrected-high, and corrected-all panels, and writes only `data/results/supplemental_challengers/test_report.json`. It compares each challenger to frozen `f0w25_norm` and the two Qwen epochs to each other with 2,000 paired entity-cluster bootstrap replicates. The three mmBERT seeds are summarized by mean, sample SD, and range without test selection. The completed owner review contains four same-entity and six non-matching rows, all high confidence; the owner confirmed they saw only the blind candidates, not the key, while deciding labels. The resulting corrected-high panel has 2,947 negatives. The [analysis](week7/SUPPLEMENTAL_CHALLENGERS.md) gives the results and limitations.

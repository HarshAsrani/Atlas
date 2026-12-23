# Atlas Hardened Encoder — draft model card

**Release status:** draft only. The three frozen checkpoints are stored locally and are not published. This card does not grant a model-weight license. D-035 licenses Atlas software and generated benchmark material separately; confirm the checkpoint release terms and preserve upstream notices before upload.

This card describes the original D-028 encoder and its formal Gate 3 result. Later mmBERT and Qwen SFT challenger scores are reported separately in the [exploratory supplemental analysis](SUPPLEMENTAL_CHALLENGERS.md), with separate [mmBERT](../week12/MMBERT_MODEL_CARD_DRAFT.md) and [Qwen](../week12/QWEN_ADAPTER_CARD_DRAFT.md) release drafts; they do not change this model's frozen evaluation. The [local release inventory](../../data/results/release_model_artifact_manifest.json) hashes all eight evaluated weight files and supporting artifacts without publishing them.

## Model summary

Atlas Hardened Encoder is a multilingual name-matching research model based on `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`. It combines a fine-tuned bi-encoder similarity score with a token-set score over the screening list. The frozen configuration uses token-set fusion weight `w = 0.25` after lowercasing and Atlas normalization. For each query, the reported score is the maximum fused score over the candidate names and aliases.

The reported model consists of three independently trained seeds (`enc_f0`, `enc_f1`, `enc_f2`). The test headline is their mean, standard deviation, and range. No test-selected seed is designated as best. The weights are not included in this repository's Git history.

## Intended use

- Research on multilingual name matching and generated spelling/character perturbations.
- Reproducing the Atlas development and held-out evaluation under its recorded data and scoring protocol.
- Comparing a learned encoder with string matching and language-model judge baselines.

## Out of scope

- Real sanctions screening, customer due diligence, compliance decisions, or automatic blocking/reporting.
- Estimating real-world recall, false-positive rate, or precision from this benchmark.
- Treating the raw fused score as a probability or reusing a benchmark threshold without an independent operational validation set.

The benchmark uses a snapshot of a live list and synthetic controls recombined from public-list tokens. It lacks customer data, geography-specific transliterations, identifiers, addresses, dates of birth, analyst review, and real-world workflow feedback. Consult current official lists and qualified compliance staff for actual screening.

## Training data and procedure

- **Source:** US Treasury OFAC enhanced SDN XML snapshot dated 2026-10-15, retrieved 2026-10-16. The source and its terms are described in [`data/README.md`](../../data/README.md).
- **Split:** entity-clustered 70/15/15 train/dev/test split. Shared names and aliases stay in one split. Training uses train entities only; dev is used for configuration selection; the test set is reserved for one frozen evaluation pass.
- **Training examples:** the A2 recipe mines hard negatives with the earlier encoder, oversamples four weak trained attacks (`middle_truncation`, `translit_collapse`, `abbreviation`, `legal_suffix`) by 3×, and stacks a second attack on 30% of attacked names. The three final seeds each use batch 32, two epochs, learning rate 2e-5, maximum length 48, and the same base model.
- **Fusion:** whole-list score `(1 - 0.25) * cosine + 0.25 * token_set`, with normalized/lowercased text. The candidate set includes primary names, strong aliases, and native-script names.
- **Held-out attacks:** flooding, homoglyph, and phonetic attacks were excluded from encoder training and were reported separately.
- **Code and versions:** training recipe D-027/D-028; recorded training environment uses PyTorch 2.14.1 and Transformers 5.20.2. See each `models/enc_f*/train_log.json` and the frozen result hashes.

The selected fusion weight followed dev-only selection and is therefore subject to development-set selection optimism. The final test pass evaluates that frozen choice; it does not remove optimism from the earlier choice among dev candidates.

## Evaluation

The test set contains 700 generated positive pairs spanning seven categories and a 3,000-name negative panel. The frozen score pool was audited after scoring. The corrected-high panel removes 48 owner-confirmed same-entity names from 2,999 non-collision negatives, leaving 2,951. The owner accepted the complete blind-sheet review; these are not multi-annotator independent labels. Collision pairs are excluded from headline metrics.

Metrics are recall at 1% FPR with 2,000 entity-cluster bootstrap replicates. The threshold is an evaluation operating point measured on this benchmark panel, not a deployable threshold. The test scores were analyzed once from frozen score files; no model or prompt was selected from the test result.

| System | Attacked recall at 1% FPR | 95% interval / seed summary | Clean recall |
|---|---:|---|---:|
| Hardened encoder, mean of 3 seeds | **68.4%** | SD 1.1 points; range 67.6–69.6 | 93.5% mean |
| Earlier `encoder_norm` | 57.6% | 54.6–60.8 | 87.9% |
| Jaro-Winkler + normalize | 36.3% | 33.6–37.8 | 83.3% |
| Qwen3.5-2B zero-shot | 22.2% | 18.3–29.8 | 27.7% |

The hardened encoder's mean gain over the earlier encoder is 10.8 points. Per-seed paired 95% intervals for the gain are +7.5 to +14.3, +5.9 to +12.7, and +6.4 to +13.9 points.

| Attack | Test recall |
|---|---:|
| abbreviation | 56.5% |
| affix strip | 81.1% |
| flooding (held out) | 15.4% |
| homoglyph (held out) | 90.9% |
| inversion | 89.7% |
| legal suffix | 82.0% |
| middle truncation | 40.9% |
| phonetic (held out) | 40.2% |
| reorder | 89.1% |
| transliteration collapse | 52.0% |
| Unicode normalization | 92.0% |
| zero-width characters | 90.8% |

The three held-out attacks together reached 44.9% recall, versus 76.0% for other attacks, a 31.1-point gap. This is the main limitation to surface: performance on several attacks remains poor even after hardening.

The API judge does not provide a comparable 1%-FPR score because its six-level vote-share score has a coarse operating curve. At its next usable point, it reached 92.8% recall at 11.7% FPR on the corrected-high panel (13.1% on the original panel). This is a separate operating point and should not be compared to the encoder's 1%-FPR headline as though the FPRs matched.

The Gate 3 analysis, per-seed details, panel provenance, and artifact hashes are in [`docs/GATES.md`](../GATES.md), [`docs/REPRODUCE.md`](../REPRODUCE.md), and `data/results/test_run_manifest.json`.

## Checkpoint and artifact identifiers

| Seed directory | Seed | Triplet SHA-256 | Weight SHA-256 |
|---|---:|---|---|
| `models/enc_f0` | 0 | `ab58f675df880280344cb26c9271ebc45438735a2ac874afb7887fb9e91fa106` | `c2c4d77499dddc99d9dd5e8eaa3c1e61fec86ada6460984a49effe0d36944306` |
| `models/enc_f1` | 1 | `be76d799f473231cdeb232a144ddb5426761e9e322cb2206218ec4f878b1a785` | `344d2ab4142c157acb54fc462a4e0ee593c0284059a304d236a33ccabe9144d7` |
| `models/enc_f2` | 2 | `c360e3f613b42528db7c0e0e2baf9e97890acbc81212479be1cc60b93b1e1f51` | `b8d9cf337875ef10cd5ea677bfd9c3a0b9f04d18055d73d088b75af706c29055` |

## Safety, privacy, and release notes

The evaluation uses public sanctions-list names and synthetic recombinations, not customer records. Names refer to real people and organizations on the public list. Do not use benchmark outputs to make decisions about real people or organizations.

The base model is identified above; confirm and preserve its upstream license and attribution in any release. Atlas software is Apache-2.0, and the specified generated benchmark material is CC BY 4.0 (D-035). Neither choice by itself sets the outbound license for a derived checkpoint. No weights or dataset are being uploaded as part of this draft.

## Citation and reproducibility

The model card should be released with the matching code revision, D-028 config, data snapshot identifier, training logs, scoring code, and all three checkpoint hashes. Reproduction instructions are in [`docs/REPRODUCE.md`](../REPRODUCE.md). Update this section with the final model repository URL, immutable revision, license, and citation only after an authorized release.

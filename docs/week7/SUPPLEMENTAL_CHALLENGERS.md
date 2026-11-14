# Supplemental challenger test analysis — 2026-11-05

**Status:** completed exploratory analysis of the separately authorized D-033 test pass. The original three-seed D-028 Gate 3 result remains the formal headline. No model, threshold, epoch count, or candidate list was selected using this test result.

## Frozen protocol and audit

One Modal call (`fc-01M6NRF4SB3MR0E3VJ2P3TCWQB`) scored three saved five-epoch mmBERT seeds with whole-list normalized fusion at `w=0.25`, and the saved one- and three-epoch Qwen LoRA adapters on one byte-identical D-028 `enc_f0` top-five shortlist. The Qwen model and tokenizer used D-032's adopted commit. The [input freeze](../../data/results/supplemental_challengers/freeze.json) records 80 hashes; the [score manifest](../../data/results/supplemental_challengers/score_manifest.json) records 15 supplemental files and preserves the original Gate 3 score hashes.

The original test audit had reviewed 447 pooled negatives and accepted 48 same-entity labels. The new pooled audit added 10 blind-sheet rows. The owner reviewed only the blind candidates, using separate model draft suggestions, and confirmed they did not inspect the key before or during labeling. They accepted four `yes` and six `no` labels, all high confidence. The [owner review](../../data/audit/supplemental_test_owner_review.csv), [combined labels](../../data/audit/supplemental_test_panel_labels.csv), and [audit lock](../../data/results/supplemental_challengers/audit_lock_manifest.json) are fixed. Of 2,999 non-collision negatives, the corrected-high panel removes 52 owner-accepted same-entity rows and retains 2,947. Corrected-all is identical because all accepted `yes` labels are high confidence. The owner-review reasons retain the original model suggestions and the owner's `---` comments where supplied. These are owner-accepted, model-assisted labels, not independent multi-rater annotation.

The predeclared [machine-readable report](../../data/results/supplemental_challengers/test_report.json) uses 700 clean positives, 6,864 attacked positives, recall at 1% panel FPR with the strict `>` threshold, and 2,000 paired entity-cluster bootstrap replicates. Per-attack values below are descriptive.

## Main results

| System | Original panel attacked recall | Corrected-high attacked recall (95% CI) | Corrected-high clean recall | Held-out attacked recall |
|---|---:|---:|---:|---:|
| Frozen D-028 `f0w25_norm` | 62.8% | 69.6% (65.2–71.8) | 93.9% | 46.4% |
| mmBERT seed 0, five epochs | 71.4% | 77.8% (73.2–80.5) | 97.6% | 59.2% |
| mmBERT seed 1, five epochs | 70.6% | 76.0% (73.2–79.1) | 96.6% | 57.1% |
| mmBERT seed 2, five epochs | 70.4% | 76.8% (73.9–78.9) | 97.3% | 56.2% |
| Qwen SFT, one epoch, D-028 top five | 78.7% | 86.5% (84.0–88.2) | 98.4% | 74.6% |
| Qwen SFT, three epochs, D-028 top five | 80.9% | 86.3% (84.1–88.0) | 98.6% | 72.7% |

The mmBERT attacked-recall **mean is 76.9%**, sample SD 0.9 points, range 76.0–77.8 on corrected-high. Its original-panel mean is 70.8%, SD 0.5, range 70.4–71.4. All three seeds are reported; none is selected as best.

| Corrected-high paired comparison | Difference in attacked recall | 95% entity-cluster CI |
|---|---:|---:|
| mmBERT seed 0 minus frozen `f0w25_norm` | +8.2 points | +4.7 to +11.9 |
| mmBERT seed 1 minus frozen `f0w25_norm` | +6.3 points | +3.9 to +10.3 |
| mmBERT seed 2 minus frozen `f0w25_norm` | +7.2 points | +4.7 to +10.8 |
| Qwen one epoch minus frozen `f0w25_norm` | +16.8 points | +14.2 to +20.9 |
| Qwen three epochs minus frozen `f0w25_norm` | +16.7 points | +13.9 to +20.8 |
| Qwen three epochs minus one epoch | −0.1 points | −2.2 to +2.2 |

The original-panel Qwen three-minus-one difference was +2.2 points (95% CI −1.6 to +5.9); on the corrected-high panel it was −0.1. Neither interval establishes a three-epoch improvement. The dev advantage of three epochs did not replicate at this test operating point.

## Attack breakdown on corrected-high

| Attack | Frozen `f0w25_norm` | mmBERT three-seed mean | Qwen one epoch | Qwen three epochs |
|---|---:|---:|---:|---:|
| abbreviation | 59.1% | 66.8% | 89.5% | 88.9% |
| affix stripping | 82.8% | 87.9% | 92.6% | 90.7% |
| flooding * | 16.9% | 31.3% | 54.3% | 48.9% |
| homoglyph * | 91.4% | 96.0% | 97.2% | 97.4% |
| inversion | 90.0% | 92.8% | 89.6% | 92.8% |
| legal suffix | 83.9% | 90.6% | 97.3% | 98.1% |
| middle truncation | 41.9% | 46.8% | 58.3% | 58.3% |
| phonetic * | 42.7% | 55.7% | 80.7% | 81.5% |
| reorder | 89.3% | 93.6% | 94.6% | 96.4% |
| transliteration collapse | 54.1% | 67.3% | 88.3% | 88.1% |
| Unicode normalization | 92.5% | 96.5% | 98.3% | 97.6% |
| zero-width | 91.3% | 96.7% | 98.1% | 97.9% |

`*` was held out of encoder training. Flooding remains the weakest attack even for the Qwen pipelines. Per-attack mmBERT means are descriptive averages across the three frozen seeds, not separate bootstrap comparisons.

## What this supports

The supplemental test supports a **stronger exploratory Case B follow-up**: both the five-epoch mmBERT encoder and the Qwen SFT pipeline beat the frozen D-028 seed-0 system at the same 1%-FPR evaluation rule on this audited panel. Qwen's end-to-end top-five pipeline has the highest descriptive attacked recall, but it requires an encoder shortlist plus a 2B-parameter judge and has no matched serving latency or cost measurement. This comparison does not select a deployment winner or revise the three-seed original Gate 3 headline (68.4% mean on its earlier 2,951-negative corrected-high panel).

The dev evidence isolates a large SFT improvement over zero-shot Qwen on a matched shortlist. This supplemental test did **not** include a zero-shot Qwen control on the D-028 shortlist, so its held-out comparison to the hardened encoder is an end-to-end pipeline comparison, not a causal estimate of SFT alone. The Qwen base/tokenizer commit was adopted after adapter training; the historical training revision is unverified. Treat these scores as a new evaluation of the saved adapters, not an exact reproduction of their earlier dev scores. The negative-panel labels are owner-accepted judgments on synthetic names, and neither panel estimates real customer prevalence or deployable precision.

The primary story can now report the original Case B hardening result and a clearly labeled follow-up: post-training the Qwen judge made the shortlist pipeline competitive or stronger on the audited benchmark, while extending SFT from one to three epochs did not improve corrected-high test recall. Publication remains separate from this local analysis.

# OpenSanctions Pairs exploratory name-pair comparison

**Run completed 2026-11-12.** The separately authorized replacement [Modal call](https://modal.com/apps/harshasrani/main/ap-vrjVv9V0eVM49guaM62YFm), `fc-01M78NNS6DAWAHRMB8YCV64FCY`, scored the seven methods fixed in [D-045](../DECISIONS.md#d-045-separate-exploratory-external-label-agreement-from-d-042-validation-2026-11-11). The [receipt](../../data/results/phase3_opensanctions_exploratory_run_receipt.json) records the runtime, score hashes, and time per method. The locked local [report](../../data/results/phase3_opensanctions_exploratory_report.json) verifies all seven saved score files and compares them with the *raw upstream* Pairs v1 labels. The earlier import-only failure scored no pairs; its [record](../../data/results/phase3_opensanctions_exploratory_attempt1_failure.json) is preserved.

## What was measured

Each method received only two caption strings per pair. There were 750 upstream-positive and 750 upstream-negative person pairs, and 250 of each organization class. The 2,000 scored pairs were fixed before inference. The remaining 6,000, including all 600 reserved blind-review rows, were not scored. This is direct **pair ranking**: there is no Atlas list retrieval, top-five shortlist, router, decision threshold, or measured alert rate in this run.

The table reports tie-aware AUROC. Intervals are 95% allocation-group bootstrap intervals from 2,000 fixed-seed replicates; pairs with an exact normalized caption, name, or alias reuse are resampled together. The person and organization strata are reported separately because their mixture was chosen for this study.

| Method | Person AUROC (95% interval) | Organization AUROC (95% interval) |
|---|---:|---:|
| D-028 encoder, seed 0 | 0.726 (0.700–0.751) | 0.844 (0.810–0.876) |
| mmBERT encoder, seed 0 | 0.784 (0.760–0.807) | 0.873 (0.840–0.902) |
| Qwen zero-shot | 0.804 (0.782–0.827) | 0.894 (0.863–0.924) |
| Qwen one-epoch SFT | 0.848 (0.828–0.867) | **0.927** (0.900–0.951) |
| Qwen three-epoch SFT | **0.867** (0.848–0.884) | 0.924 (0.896–0.950) |
| Jaro-Winkler | 0.765 (0.741–0.788) | 0.858 (0.823–0.893) |
| Token-set | 0.789 (0.765–0.811) | 0.839 (0.802–0.874) |

Against D-028 on these **same pairs**, the three-epoch Qwen AUROC difference is +0.141 for people (paired bootstrap interval +0.119 to +0.163) and +0.080 for organizations (+0.056 to +0.108). One-epoch Qwen differs by +0.122 (+0.102 to +0.143) and +0.083 (+0.059 to +0.110), respectively. These are comparisons to raw dataset labels, not independently verified identity truth. The small ordering reversal between one- and three-epoch Qwen on organizations is descriptive; this report did not predeclare a direct epoch-difference test or use these results to select a final model.

The report includes cross-class score ties and source-specific AUROCs where a source cohort has at least 25 examples of each label. Source cohorts overlap, and their values are diagnostics rather than additional independent tests. Qwen used the reference PyTorch convolution fallback in this scoring image, so the recorded scoring seconds are not optimized serving latencies.

## Interpretation and next boundary

The separate 300-row owner review disagreed with upstream labels on 34 rows and flagged 114 name-only ambiguities and eight possible Atlas overlaps. Those 300 rows are **in the unscored holdout**, not in this table, so their label changes cannot be applied to the 2,000 scored pairs. The result supports an exploratory statement that the fine-tuned Qwen pair scores rank this selected Pairs v1 sample more consistently with its raw labels than D-028 does. It does not establish verified identity accuracy, independent generalization, a 1%-FPR operating point, whole-list screening performance, or deployment cost.

The stronger D-042 evaluation still requires an independent review of the fixed 59-row packet, any triggered expansion, overlap/source resolution, and a new lock before touching the 6,000 held-out pairs. No independent reviewer is currently available. Keep the holdout sealed and the original Gate 3 test passes closed. For Week 10, the BF16, float32-head, and accelerated Transformers active-Qwen gates failed; D-046 calls for a D-028 active endpoint with Qwen shadow output before deployed load measurements.

## Post-hoc pair F1 diagnostic (2026-11-14)

The original study locked AUROC without a match/no-match cutoff. At the owner's request, a separate [diagnostic report](../../data/results/phase3_opensanctions_f1_diagnostic.json) computes F1 from the **same saved 2,000 scores and raw upstream labels**, without rescoring models or opening the 6,000-pair holdout. For each method and person/organization stratum, five deterministic folds keep exact-name allocation groups together. Each fold uses the other four folds to select the F1-maximizing cutoff, then applies that cutoff to its held-out pairs. The table pools those out-of-fold predictions. To reproduce, run `python3 scripts/phase3_opensanctions_f1_diagnostic.py` in a scratch copy: the script writes its output to the saved report path.

The [original diagnostic source](phase3_opensanctions_f1_diagnostic_20261114.txt) is preserved exactly as hashed in the saved report. The active script was reformatted on 2026-12-20; a scratch run reproduced every saved field except the script's own hash, without overwriting the historical report.

| Method | Person F1 | Organization F1 |
|---|---:|---:|
| D-028 encoder | 0.719 | 0.754 |
| mmBERT encoder | 0.763 | 0.797 |
| Qwen zero-shot | 0.808 | 0.879 |
| Qwen one-epoch SFT | 0.835 | 0.902 |
| Qwen three-epoch SFT | 0.833 | 0.907 |
| Jaro-Winkler | 0.749 | 0.805 |
| Token-set | 0.814 | 0.804 |

These are post-hoc exploratory pair-classification numbers on deliberately balanced 50/50 strata. The cutoffs differ by method, stratum, and fold; they are not a single deployable policy. F1 depends on match prevalence, and the dataset's original labels have the review caveats above. This diagnostic does not change the locked AUROC result, validate a 1%-FPR point, or establish real-traffic precision.

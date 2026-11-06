# Week 7 (Days 43-49, 30 h): final model, test scored once, Gate 3

| Day | Task | h |
|---|---|---|
| 43 | Final model selection on dev; freeze config | 2 |
| 44-45 | **3 seeds** on the final config (work 3 h, GPU overnight); variance bars | 5 |
| 46 | **Test set scored once:** judge vs encoder vs Jaro-Winkler on band examples and overall; held-out-attack generalization gap | 4 |
| 47 | Adversarial re-eval on test (judge, encoder, normalization on/off) | 5 |
| 47 | Publish model card (Case A) or the hardened encoder (Case B) on HF | 2 |
| 48 | Gate 3 decision and write-up | 2 |
| 49 | **Write-up #2** (blog): results, ablations, honest negatives | 5 |
| daily | OSS: shortlist 3 candidate issues | 3 |
| | Debug buffer | 2 |

**Public hook:** model card + blog #2.
**Cut order if slipping:** HF publishing to Week 8; blog #2 to Week 8.

## Gate 3 result (test scored once 2026-10-29; reported 2026-11-03)

On the corrected-high panel, the frozen final encoder reached **68.4% mean attacked recall at 1% FPR** across seeds 0–2 (SD 1.1 points; range 67.6–69.6), with mean clean recall 93.5%. The pooled held-out-attack recall was 44.9%, versus 76.0% on the other attacks. Original and corrected-high comparator results, per-seed paired intervals, the attack breakdown, and audit provenance are recorded in [GATES.md](../GATES.md); the reproducible test artifacts are listed in [REPRODUCE.md](../REPRODUCE.md).

**Documentation status (2026-11-03):** unpublished drafts are ready for review: the [hardened-encoder model card](../week7/MODEL_CARD.md) and [results write-up](../week7/RESULTS_BLOG_DRAFT.md). The README is refreshed with the Gate 3 result. Publishing remains pending license and Hugging Face eligibility checks. The D-030 SFT ablation remains a separate dev-only result with no test score; its place in the project story is deferred until the remaining Phase 2 work is complete.

**Phase 2 update (2026-11-04):** D-031's dev-only challenger run is complete. On the corrected-high panel, the three five-epoch mmBERT seeds average 78.3% attacked recall at 1% FPR (SD 0.8; range 77.3–78.8), and three-epoch Qwen SFT reaches 88.8% on the frozen D-028 top-five pipeline. These results are exploratory and do not alter the original Gate 3 result. One separately authorized supplemental test pass remains after the system list and hashes are frozen and the new pooled blind review is prepared. See [D-031](../DECISIONS.md#d-031-mmbert-and-expanded-qwen-challenger-runs-2026-11-04) and [the challenger protocol](../CHALLENGER_REPRODUCE.md). Revisit the SFT story during this closeout; do not update the results post with test claims before the supplemental audit is complete.

**Phase 2 update (2026-11-05):** The separately authorized D-033 supplemental pass completed in one Modal call. All three mmBERT seeds and both Qwen epoch adapters were scored once; 15 files are hashed in `data/results/supplemental_challengers/score_manifest.json`. A new pooled blind sheet added 10 rows beyond the 447 originally reviewed rows. The owner reviewed only blind candidates, accepted four additional same-entity labels, and marked all 10 high confidence; the combined audit was locked before analysis. On the new corrected-high panel (2,947 negatives), mmBERT's three-seed mean attacked recall was **76.9%** (SD 0.9 points); Qwen one and three epochs reached **86.5%** and **86.3%** on the same D-028 top-five shortlist. The Qwen three-minus-one paired difference was −0.1 points (95% CI −2.2 to +2.2). The frozen Gate 3 headline above remains unchanged. See [the supplemental analysis](../week7/SUPPLEMENTAL_CHALLENGERS.md) and [updated results draft](../week7/RESULTS_BLOG_DRAFT.md). Model and dataset publication remain open.

# Separate score-blind review of 300 OpenSanctions pairs

**Status, 2026-11-11.** The owner reviewed a fixed 300-row blind sample with an AI-assisted draft, then revised 13 labels after inspecting a 59-row follow-up packet. The [saved mechanical audit](../../data/results/phase3_opensanctions_pairs_stage1_audit.json) hashes the final private review and upstream key; it contains IDs and counts, not gated names. The owner confirmed that these judgments remain their preferred review record. They are **not** the reference labels for D-045's disjoint 2,000-pair exploratory model comparison.

| Upstream Pairs v1 cell | Reviewed | Owner `yes` | Owner `no` | Owner/upstream disagreements | Caption-only ambiguity flags |
|---|---:|---:|---:|---:|---:|
| Person positive | 100 | 100 | 0 | 0 | 50 |
| Person negative | 100 | 23 | 77 | 23 | 46 |
| Organization positive | 50 | 50 | 0 | 0 | 3 |
| Organization negative | 50 | 11 | 39 | 11 | 15 |
| **Total** | **300** | **184** | **116** | **34** | **114** |

All 300 owner confidences are recorded as `high`; eight rows have possible-Atlas-overlap flags. All 34 disagreements are owner `yes` where Pairs v1 says `negative`. This compares **two label sources**, never model predictions. The owner's close-name rule accepts reordering, immaterial added words, and added or missing middle names as a match. That rule is useful for deciding whether a name deserves review, but a close name alone cannot establish that two source records refer to one real person or organization. The source includes aliases and other metadata, and the pinned v1 pair file does not give a per-pair rationale. The audit therefore presents disagreement and ambiguity as evidence about label quality and task definition, without declaring either label source universally correct.

The 300 reviewed rows are nested in a sealed 600-row reserve. All 600 are in the **6,000 unscored holdout**, disjoint from the 2,000 exploratory score cohort. The assisted review and owner second pass do not meet D-042's independent second-review requirement. The 59-row blind packet remains available for a different reviewer if one becomes available; the predeclared reserve expansion and source/overlap checks are still required before any stronger held-out identity claim. D-045's exploratory report will link this page as context and will use raw upstream labels only on its separate, locked 2,000-pair cohort.

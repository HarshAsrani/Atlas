# Day 21: panel audit, power rerun and the Gate 2 decision (dev only)

Outcome: **Case B** (D-024). Everything here is dev; the test set was not scored. Commands for each step: [../REPRODUCE.md](../REPRODUCE.md).

## What happened, in order

1. **API judge, full dev runs** (D-022). `gpt-6-luna`, k = 5 votes per pair, raw and normalized, 52,985 pairs each. Results and sanity controls: [DAY20_BASELINES.md](DAY20_BASELINES.md). At 1% FPR the score has to sit on the top level, where 401 negatives tie, so strict recall is 0.0.
2. **Why the judge flags so many negatives.** 404 of 3,000 panel negatives got 5 of 5 Yes. An audit of 30 of them (owner labels) showed many are near-spellings of the listed name: the panel is "negative by construction" (D-014) and only rejects exact string matches.
3. **Audit and pooled review** (D-023). 30 owner labels, then 200 more drafted by the model from the owner's rule, of which 160 the owner accepted and 40 were never reviewed; then a pooled review of 323 further negatives at or above the 1%-FPR threshold of any headline system. Merged in `data/audit/dev_panel_labels.csv` (553 rows). Contamination estimate: about 235 of 2,997 non-collision negatives (7.8%) are real matches (`scripts/audit_estimate.py`).
4. **Corrected panel.** Confirmed matches are removed from the negatives for every system. Gate panel: high-confidence and owner labels removed (64, leaving 2,933). Sensitivities: original (2,997) and all flagged removed (126). Reports: `dev_baselines_corrected_{high,all}.json`.
5. **Power rerun** (D-008 note, Day 21). Encoder + normalize against Qwen3.5-2B on the gate panel: smallest detectable gain 7 points, so Case A needs a gain of at least 7 with a paired CI lower bound above 0, and Case B is a CI that includes 0 with a gain below 4.2, or a CI upper bound below 7. Recorded before the comparison was computed. A sensitivity run with `gpt6_luna` is in `data/pairs/dev_power_encoder_norm_gpt6_luna_corrected_high.json`.
6. **Gate 2 comparison** (D-024): `data/results/dev_gate2_compare.json`.

## Gate 2 result (attacked pooled recall at 1% FPR, dev, gate panel)

| system | recall | difference to encoder_norm (54.7) | 95% paired CI | case |
|---|---|---|---|---|
| qwen35_2b (best judge variant) | 24.7 | -30.0 | -35.8 to -22.3 | **B** |
| qwen35_2b_norm | 22.4 | -32.3 | -37.7 to -25.3 | B |
| gpt6_luna, gpt6_luna_norm | 0.0 | -54.7 | -56.8 to -51.3 | B |

Same verdict on the original panel (-29.2, CI -34.8 to -20.7) and with every flagged negative removed (-27.6, CI -33.1 to -18.8). Pre-declared sensitivity (spelling_variant, typo, partial; 3,232 rows): -28.4 (CI -33.4 to -20.5).

## Recall at other FPRs (gate panel; `scripts/fpr_table.py`, `>=` operating points, actual FPR in brackets)

| system | 1% | 2% | 5% | 10% | 15% | 20% |
|---|---|---|---|---|---|---|
| jw_norm | 35.7 | 38.9 | 44.5 | 49.4 | 53.1 | 55.9 |
| encoder_norm | 54.5 | 59.7 | 69.0 | 74.6 | 78.2 | 81.0 |
| qwen35_2b | 23.4 | 37.0 | 55.3 | 70.9 | 78.0 | 82.2 |
| gpt6_luna | - | - | - | - | 93.4 (FPR 11.6) | 94.8 (FPR 16.3) |

## How to read it

- The Case B verdict is under the pre-registered metric, recall at 1% FPR. `gpt6_luna` scores 0.0 because its six-level score cannot go below about 11% FPR, not because it detects nothing: at 11.6% FPR it catches 93.4% of attacked positives against about 75% for the encoder at 10%. It is not evidence the API judge is worse at higher FPR.
- The labels behind the corrected panel are model drafts the owner accepted (some never reviewed), not independent human labels.
- Open: the owner will revisit with n = 20 samples per pair (a continuous API score). That is a new scoring rule and needs its own DECISIONS note before the run. The test panel is audited after the single test scoring pass (D-023 item 6).

## Data cleanup done on the way

Qwen normalized scores were first written with a bf16 readout (0.125 grid); the owner reran them in fp32 (D-021) and the files in the repo are the fp32 ones.

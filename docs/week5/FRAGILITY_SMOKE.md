# Week 5 two-attack fragility smoke

**Status (2026-11-03):** complete. The Week 7 final system already has a full 12-attack evaluation;
this is a short dev-only readout of the two held-out attacks with the weakest final-encoder recall:
`phonetic` and `flooding`.

Run `python scripts/fragility_smoke.py` to summarize existing `f0w25_norm` scores on the original,
corrected-high and corrected-all dev negative panels. It reports attack row counts, recall at 1% FPR,
randomized tie recall and 95% entity-cluster bootstrap intervals in
`data/results/dev_fragility_smoke.json`. It performs no model inference and cannot read test files.

Because the full 12-attack results already exist, this required no new attack generation or
test-scoring pass. Its purpose is a compact, reproducible fragility check for the two weakest
held-out attacks.

At 1% FPR, using the existing `f0w25_norm` dev scores and 2,000 entity-cluster bootstrap
replicates:

| Attack | Original panel | Corrected-high | Corrected-all |
|---|---:|---:|---:|
| phonetic (473 rows) | 40.2% (27.4–45.2) | 44.8% (40.0–50.3) | 47.4% (41.7–52.0) |
| flooding (699 rows) | 11.7% (5.6–18.2) | 19.3% (15.4–24.8) | 22.6% (17.3–27.2) |

The machine-readable results are in `data/results/dev_fragility_smoke.json`.

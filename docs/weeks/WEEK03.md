# Week 3 (Days 15-21, 33 h): full eval, attacks, baselines, Gate 2

**Goal:** dev and test sets at final size, 12 attacks, four baselines, and the Gate 2 decision following the pre-registered table.

| Day | Task | h |
|---|---|---|
| 15 | Scale to dev 700 + test 700 recall pairs and 3,000-name negatives panels (dev, test); edge cases (single-token, very short, long organization names, collisions); near-duplicate checks; collision and weak-alias sets built separately | 5 |
| 16 | **50-pair gold slice** (stratified, from test; blank labels) -> owner labels (~2 h); datasheet draft; revisit the similarity filter (SequenceMatcher vs Levenshtein) using gold results | 4 |
| 17 | Attacks 1-6 in `src/atlas/attacks.py` (separate from the pair generator; path changed from `eval/attacks/`, D-016): homoglyph, zero-width, Unicode normalization, transliteration collapse, reordering, truncation; unit tests; normalization preprocessing as its own function | 7 |
| 18 | Attacks 7-12: suffix/prefix, phonetic, abbreviation, legal suffix, flooding, inversion; unit tests; **choose the 3 held-out attacks** for SFT and record them | 6 |
| 19 | Baseline 0 (Jaro-Winkler, token-set) and baseline 1 (fine-tuned encoder on train seeds); clean and attacked dev; **rerun `scripts/power_check.py` on attacked dev queries with the encoder (D-015 prerequisite for Gate 2)** | 5 |
| 20 | Baseline 2 (Qwen3.5-2B zero-shot) and baseline 3 (frontier API; pin model version and date; log cost) | 4 |
| 21 | Metrics, CIs, paired differences, Pareto; **Gate 2 decision** per GATES.md (read the power rerun first; apply D-008 if the smallest detectable gain is above 5); report ties at the threshold for the judge score (D-015); write the result and the chosen case | 2 |

**Status (Day 19):**
- Day 15 done: full-size dev and test sets, weak and ambiguous sets, edge cases and near-duplicates (D-016 items 1-4).
- Day 16 half done: the 50-pair gold slice is built and waiting for the owner's labels; the similarity-filter revisit is blocked on them and has a conflict to settle (D-016 item 6). Datasheet draft done.
- Days 17-18 done: 12 attacks, `normalize`, attacked dev set; held-out attacks recorded (D-016 items 7-12).
- Day 19: Jaro-Winkler and token-set scored on clean and attacked dev, with and without `normalize` (`docs/week3/DAY19_BASELINES.md`); encoder code, 36,851 training triplets and instructions ready, **training waits for the owner's Mac**; the power rerun is interim until the encoder's scores exist.

**Status (Day 21):** Gate 2 applied: Case B (D-024). Power rerun moved the Case A threshold to 7 points (D-008 note). Panel audit and corrected panel: D-023. The n = 20 revisit for the API judge is open.

**Exit:** Gate 2 table applied; Case A or B recorded in DECISIONS.md.
**Cut order if slipping:** run the frontier API on a subset of attacks; shrink the negatives panels to 2,000 (note the lost resolution); never cut the Jaro-Winkler baseline.

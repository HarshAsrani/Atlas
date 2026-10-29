# Next session: start here (Day 22)

Branch: `claude/serene-wright-hj8g4y`. Read, in order: `CLAUDE.md` (auto-loaded), this file, [REPRODUCE.md](REPRODUCE.md) (what has been run and how to rerun it), `docs/GATES.md` ("Gate 2 result" block), `docs/DECISIONS.md` (D-022 to D-024 for the latest), [week3/DAY21_GATE2.md](week3/DAY21_GATE2.md), then `docs/weeks/WEEK04.md`. [CODE_STATUS.md](CODE_STATUS.md) has the module and script reference. Skip the rest until needed.

## First commands
```
git pull origin claude/serene-wright-hj8g4y && git lfs pull      # sdn_enhanced.xml is Git LFS (110 MB)
pip install -e ".[dev,analysis]" && make check                   # ruff + pytest, expect all green
make verify                                                      # rebuilds the deterministic dev files and compares them (about 15 minutes, CPU)
```
Nothing here needs an API key or a GPU. Never print or commit `OPENAI_API_KEY`.

## Where we are
Weeks 1-3 are done on **dev**. Gate 2 (D-024) is **Case B**: the best judge variant is far below the better baseline (encoder + normalize, 54.7% attacked recall at 1% FPR), so Weeks 4-7 harden the encoder and judge SFT becomes a time-boxed negative-result ablation. The test set is built, hashed and **not scored**.

## Week 4 progress
Contamination probe done, no flag (D-025 result note). Tokenization study done (owner ran it on the Mac): token inflation does not explain the per-attack drops, `normalize` restores tokens exactly ([week4/TOKENIZATION.md](week4/TOKENIZATION.md)). Gate 2 write-up and blog platform pending the owner's pick.

## Week 4 hardening
D-027 arms run on the Mac: A2 selected (66.4% vs 54.7% attacked recall at 1% FPR, +11.7, CI +9.0 to +15.4). Final configuration run and frozen (D-028): 69.65% mean attacked recall at 1% FPR (sd 0.77, 3 seeds) against 54.7% for the baseline. Next: Gate 3 prerequisites (copy the weights somewhere durable, build `test_attacked.csv` and the test shortlist, decide on the API-judge rule, generalize `make_pool_review.py` to `--tag test`), then score the test set once.

## Open items (owner decisions; do not start without them)
1. **Encoder hardening (Week 4).** Design in D-027 (Proposed): confirm it, then code the round-2 hard-negative mining and the training mix, train arms on the Mac, select on dev. Blog platform is the Hugging Face blog (D-026); the first post waits for the test numbers.
2. **n = 20 revisit** of the API judge (continuous score). Needs a DECISIONS note with the rule stated before the run; dev only; cannot change D-024.
3. **Test panel audit** (D-023 item 6): pool after the single test scoring pass, rule frozen first, owner reviews every row the draft marks yes or low confidence.
4. **Label provenance.** Decided 2026-10-28: the 40 unreviewed draft labels are not reviewed and are used as they are (D-023 addendum).
5. **Open choices** still in D-012: code licence, blog platform, OSS target.

## Rules that bite
Test set scored once. No tuning or selection on test or gold. A change to a Decided item needs a new DECISIONS entry. `make_pairs.py` refuses to overwrite the test set; do not delete it. Commit and push to the branch named above; no PR unless asked.

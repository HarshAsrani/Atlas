# Next session: start here (Week 4 done on dev; next is Gate 3 preparation)

Branch: `claude/serene-wright-hj8g4y`. Read, in order: `CLAUDE.md` (auto-loaded), this file, [REPRODUCE.md](REPRODUCE.md) (every step run so far and how to rerun it), `docs/GATES.md` (Gate 2 result block, Gate 3 row), `docs/DECISIONS.md` (D-022 to D-028 for the latest), [week4/FINAL_RUN.md](week4/FINAL_RUN.md), then `docs/weeks/WEEK07.md` (Gate 3 plan). [CODE_STATUS.md](CODE_STATUS.md) is the module and script reference. Skip the rest until needed.

## First commands
```
git pull origin claude/serene-wright-hj8g4y && git lfs pull      # sdn_enhanced.xml is Git LFS (110 MB)
pip install -e ".[dev,analysis]" && make check                   # ruff + pytest, expect all green
make verify                                                      # rebuilds the deterministic dev files and compares them (about 15 minutes, CPU)
```
For the API judge, copy `.env.example` to `.env` and put the key in `OPENAI_API_KEY`; the example also documents the optional API URL/endpoint and Modal settings. `.env` is ignored by Git. Never print or commit it. Modal can use the token fields in `.env` or the one-time `modal setup` login. Mac steps (training, encoder scoring, shortlists) need `make install-encoder` (torch 2.14+, transformers 5.20.2).

## Where we are (dev only; the test set is built, hashed and not scored)
| Item | Status |
|---|---|
| Weeks 1-3: data, 12 attacks, five baselines, panel audit, power check | Done (D-022 to D-024) |
| Gate 2 | **Case B**: the best judge variant is far below the encoder with normalize (24.7% vs 54.7% attacked recall at 1% FPR) |
| Contamination probe (D-025) | Done, no flag (-0.25 points, CI -0.65 to +0.12) |
| Tokenization study | Done ([week4/TOKENIZATION.md](week4/TOKENIZATION.md)): token inflation does not explain the per-attack drops; `normalize` restores tokens exactly |
| Encoder hardening (D-027) | Done: A1 mined negatives +10.7, A2 +11.7, A3 fusion with token-set +4.1 over A2 |
| **Final configuration (D-028)** | **Frozen.** A2 recipe + fusion w = 0.25, seeds 0-2: attacked recall at 1% FPR **69.65% mean, sd 0.77** (68.9 to 70.4), against 54.7% for the baseline. Freeze record: `data/results/dev_final_summary.json` (commit `ff1dd05`) |

## To do next: Gate 3 preparation (test remains unscored)
Order: item 3 is decided; complete item 1 on the Mac, then item 2 as one scoring pass (including the single API run authorized by D-029), hash the score files, then do item 4.

1. **Keep the frozen weights safe (owner, Mac).** `models/enc_f0`, `enc_f1`, `enc_f2` are git-ignored; rerunning `make final` would overwrite them and break the hashes.
   - Check each `model.safetensors` against `weights_sha256` in `dev_final_summary.json` (`shasum -a 256 ...`).
   - Copy each whole folder to a durable place. Proposed: one **private Hugging Face model repo** `<username>/atlas-name-encoder` with folders `seed0/ seed1/ seed2/` and a README holding the hashes, the training commit `a2b3c7b`, the fusion weight 0.25 and the date (`hf upload <username>/atlas-name-encoder models/enc_f0 seed0`, and the same for seeds 1 and 2). Name still to be confirmed; start private, make it public after the test results.
   - Optionally `chmod -R a-w models/enc_f*`. Tell me the location so the docs record it.
2. **Build the test inputs (me for the CPU parts, owner for the Mac parts).**
   - `test_attacked.csv`: `make_attacked.py --tag test` (CPU, seconds, refuses to overwrite). Built for this handoff and ready to commit.
   - Scores of the compared systems on the test set, written once, all in one pass: the three frozen seeds (`score_systems.py --tag test --encoder models/enc_fN --encoder-name enc_fN`, then `score_fusion.py --tag test --encoder models/enc_fN --weights 0,0.25 --name fN`), the v1 encoder, Jaro-Winkler and token-set (each at its better of normalize off or on).
   - The encoder shortlist for the judges: `make_candidates.py --tag test --encoder models/encoder_v1` (Mac), then `modal run scripts/modal_judge.py --tag test` for the Qwen judge (the comparator named in D-028).
   - The one raw API judge pass from D-029: with `OPENAI_API_KEY` filled in `.env`, run `python scripts/score_api_judge.py --tag test` once after the shortlist is ready. Do not use `--normalize` or `--fresh`; record its cost and model details, and never print or commit the key.
3. **API-judge rule (decided A, D-029).** The owner authorized one raw k = 5 test run of `gpt-6-luna` because the data are public OFAC-derived examples and contain no proprietary customer data. Report it only as a secondary result at its measured usable operating point, not as a 1% FPR result.
4. **Prepare the test-panel audit (prepared; run after test scoring).** `make_pool_review.py` accepts `--tag test` and its default list includes the three final-seed systems and `gpt6_luna`. Checklist: [GATE3_TEST_PANEL_AUDIT.md](GATE3_TEST_PANEL_AUDIT.md). Procedure (D-023 item 6): score files written once and their SHA-256 recorded in the run manifest before any test negative is labelled; blind review sheet; the owner reviews every pooled row the draft marks yes or low confidence plus a random tenth of the rest; labels fixed before any test metric is computed; report the original and the corrected panel.

Then: score the test set once (Gate 3, WEEK07 Day 46), headline = mean over the three seeds with sd and range (D-028), held-out-attack gap, then the first public write-up.

## Other open items
- **n = 20 revisit** of the API judge (continuous score): needs its own DECISIONS entry with the rule stated first; dev only; cannot change D-024. Settle it before any API test run.
- **Serving smoke test** (Modal + vLLM, WEEK04 Day 26): parked by the owner; it also feeds the OSS-contribution track.
- **Blog:** platform is the Hugging Face blog (D-026); the first post waits for the test numbers. Personal-post eligibility on Hugging Face is not checked yet (parked).
- **Repo name:** GitHub repo rename (suggested `atlas-name-screening`) undecided; if renamed, update the links in the README and `data/README.md`.
- **Labels:** the 40 unreviewed draft panel labels stay as drafts (D-023 addendum); any use of the corrected panel carries the provenance sentence.
- **D-012 leftovers:** code licence, OSS target.

## Rules that bite
Test set scored once. No tuning or selection on test or gold. The final configuration (D-028) does not change before the test run. A change to a Decided item needs a new DECISIONS entry. `make_pairs.py` refuses to overwrite the test set; do not delete it. Commit and push to the branch named above; no PR unless asked.

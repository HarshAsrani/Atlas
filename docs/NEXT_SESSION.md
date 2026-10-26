# Next session: start here (Day 20, Week 3)

Branch: `claude/exciting-gauss-ri8t02` (the session's designated branch; `main` is merged into it). Read, in order: `CLAUDE.md` (auto-loaded), this file, `docs/CODE_STATUS.md` (what the code does now, with flowcharts), `docs/PROJECT_PLAN.md` (§5 ledger), `docs/GATES.md` (including the "Locked on Day 14" block), `docs/DECISIONS.md` (D-005 to D-016), `docs/weeks/WEEK03.md`, `docs/week3/DAY19_BASELINES.md`, `data/README.md`. Skip everything else until needed.

## First commands
```
git pull origin claude/exciting-gauss-ri8t02 && git lfs pull   # sdn_enhanced.xml is Git LFS (110 MB)
pip install -e ".[dev,analysis]" && python -m pytest -q          # expect 104 passing, no LFS needed
python scripts/perturb_coverage.py --seed 0                      # needs the XML; ~10 s; expect 17,556 seeds
make pairs                                                       # rebuilds data/pairs/dev_proto_*; no diff expected
```
The encoder extra (`pip install -e ".[encoder]"`, torch + transformers) is only needed to train or score the encoder.

## Where we are (Days 15-19 done)
- **Sets (Day 15-16):** dev and test recall sets (700 pairs each, 100 per positive category), negatives panels (3,000 names each), weak-alias confirm-only sets, collision sets, near-duplicate checks, all with manifests and hard invariants. `make_pairs.py --split test` refuses to overwrite; **the test set is scored once** (D-007).
- **Attacks (Day 16-17):** 12 attacks in `src/atlas/attacks.py`, a `normalize()` defence, held-out attacks homoglyph, phonetic, flooding (D-016). `data/pairs/dev_attacked.csv`: 700 pairs -> 6,897 rows.
- **Gold slice and encoder pipeline (Day 17-18):** `data/gold/gold_slice.csv` (50 pairs, labels blank), `data/train/encoder_triplets.csv` (36,851 rows, train entities only), `scripts/train_encoder.py`, `scripts/score_systems.py --encoder`.
- **String baselines on dev (Day 19):** Jaro-Winkler clean recall 81.1% at 1% FPR, attacked 22.5%, with `normalize` 33.9% (+11.4). Token-set cannot reach 1% FPR (186 of 2,997 negatives tie at 1.0). Headroom is in reorder, truncation, flooding, inversion, abbreviation (all <= 13%). Details: `docs/week3/DAY19_BASELINES.md`.
- **Interim power rerun (attacked queries, two string systems):** smallest detectable gain 4 points at the measured 13.7% disagreement (3 at half, 6 at double). The thresholds stand for now (D-008). The rerun that counts needs the real encoder.
- **Decided:** D-013 (native-script categories), D-014 (panel), D-015 (screening list = primary + strong aliases + native names; judge score = log-odds of "same entity"), D-016 items 1-16 (Day 14-19 build choices).
- **Serving fixes** are on `main`. Not ported: the Makefile `PYTHON` variable.

## Day 20 task (5 h): see WEEK03.md
Baseline 2 (Qwen3.5-2B zero-shot judge) and baseline 3 (frontier API; pin the model version and date, log cost). Judge score per D-015: logprobs where the API offers them, otherwise vote share over k samples; verbalised confidence only as a labelled last resort with checks. Report ties at the threshold (best- and worst-case recall). Day 21: metrics, Pareto, Gate 2 decision (read the power rerun first; apply D-008 if the smallest detectable gain is above 5).
- Nothing may be tuned on the test set or the gold slice (D-007).
- The API needs network access: the owner said huggingface.co is allowed; the frontier API host and key (environment secret) are still to be settled.

- **Encoder done (D-017):** trained (batch 32), scored lowercased. Encoder + normalize attacked 52.6% vs Jaro-Winkler + normalize 33.9%; it is the comparator. Weak spots: typos (39% clean), middle_truncation, phonetic, flooding. Power rerun (proxy pair): smallest detectable gain 6 points; redo on Day 21 with encoder vs the best judge, then apply D-008.

## Waiting on the owner
0. **Run the judge on your Mac** (`docs/RUN_JUDGE.md`): shortlist, 200-pair trial, then both variants; push the results. Confirm D-019 item 2 (encoder shortlist, k = 5). Add `OPENAI_API_KEY` and allow `api.openai.com` (and, for weight downloads in the sandbox, the Hugging Face file hosts `*.hf.co`).
1. **Retrain with lowercase training texts?** Optional (the scoring-time fold already works); only if typos matter. Decide after Day 20.
2. **Label `data/gold/gold_slice.csv`** alone (50 pairs, 30-60 min; `data/gold/LABELING.md`; do not look at the categories), then `python scripts/gold_report.py`. Also confirm D-016 item 6: gold results diagnose the similarity filter, any change is chosen on dev.
3. **D-016 item 14:** confirm that the Gate 2 comparator is each baseline at its better of `normalize` off/on (chosen on dev).
4. **Weights route:** Hugging Face Hub (recommended; private repo needs `HF_TOKEN` as an environment secret), see `docs/TRAIN_ENCODER.md`.
5. Gate 1 leftovers: OSS target, Modal billing evidence (`docs/week1/GATE1_CHECKLIST.md`).
6. Case B has a 3-point band below the detectable effect (4 points): fine to leave as pre-registered?
7. Later (by Day 30): code license, blog platform, GPU price check.

## Suggested first prompt for the next session
> Read `docs/NEXT_SESSION.md` and the files it lists, run the first commands, and confirm the tests pass (104) and the coverage script prints 17,556 seeds. Then ask me the open questions in that file. After that, do the Day 20 task from `docs/weeks/WEEK03.md`. Keep ponytail mode, explain what you do, and commit and push when done.

## Gotchas
- Parsing the 110 MB XML takes about 5 s per `load_seeds()` call; unit tests use a tiny synthetic XML and need no Git LFS.
- `scripts/score_systems.py` takes ~14 min (token-set is slow), `report_baselines.py` ~5 min, `power_check.py --systems` ~25 min: run them in the background.
- `python -m pytest` runs with coverage on by default (`pyproject.toml`).
- Ponytail: no new abstractions beyond what the day needs; comments say why, not what.
- Do not rerun the design councils; their conclusions are in DECISIONS.md.
- Keep `docs/CODE_STATUS.md` current with every code change (rows, flowcharts, test count).

# Next session: start here (Day 15, Week 3)

Branch: `claude/exciting-gauss-ri8t02` (the session's designated branch; `main` is merged into it). Read, in order: `CLAUDE.md` (auto-loaded), this file, `docs/CODE_STATUS.md` (what the code does now, with flowcharts), `docs/PROJECT_PLAN.md` (§5 ledger), `docs/GATES.md` (including the "Locked on Day 14" block), `docs/DECISIONS.md` (D-005 to D-014), `docs/weeks/WEEK03.md`, `data/README.md`, `docs/week2/DAY11_REVIEW.md`, `docs/week2/NATIVE_SCRIPT_ANALYSIS.md`. Skip everything else until needed.

## First commands
```
git pull origin claude/exciting-gauss-ri8t02 && git lfs pull   # sdn_enhanced.xml is Git LFS (110 MB)
pip install -e ".[dev,analysis]" && python -m pytest -q          # expect 63 passing (about 11 s), no LFS needed
python scripts/perturb_coverage.py --seed 0                      # needs the XML; ~10 s; expect 17,556 seeds
make pairs                                                       # rebuilds data/pairs/dev_proto_*; no diff expected
```

## Where we are (Week 2 closed, Days 8-14)
- **Seeds and split:** 17,556 seeds from the OFAC enhanced XML; entity-level split `data/splits/split_v1.csv` (70/15/15, seed 0).
- **Perturbations (7 positive categories + common_name_fp):** exact 17,556, transliteration 4,265, spelling_variant 10,456, alias 7,692, native_alias 910, typo 17,432, partial 14,981, common_name_fp 7,509 (seed 0, whole list). `transliteration` = the primary name's own translation, `native_alias` = another listed native-script alias (D-013).
- **Pair builder:** `make pairs` writes the dev prototype (200 pairs, 1,000 names) with a manifest. The full dev size (700 / 3,000) also builds: 100 pairs per category, 3 panel collisions.
- **Stats and baseline:** `stats.py` (recall at FPR, precision at prevalence, cluster bootstrap, paired difference, latency CI), `baselines.py` (Jaro-Winkler against primary names; Levenshtein as a second matcher). On the prototype, Jaro-Winkler has recall 35.2% at 1% FPR: 100% exact, 75% typo, 57% spelling_variant, 14% partial, 0% alias, native_alias and transliteration (those strings are not in a primary-name list, by design, D-014).
- **Gate 2 power check:** smallest detectable gain 4 points (3 at half the measured disagreement, 5 at double). Not above 5, so thresholds are unchanged (D-008). Design locked in `docs/GATES.md`.
- **Decided since Day 9:** D-013 (native-script categories), D-014 (panel, screening list, rapidfuzz).
- **Confirmed by the owner:** weak aliases held out of the headline positives (D-007, D-012a).
- **Gate 1 (owner, Day 10):** smoke test run; OSS target not chosen; Modal billing not recorded.
- **Serving fixes** are on `main` (`8416dcf`). Not ported: the Makefile `PYTHON` variable.

## Day 15 task (5 h): see WEEK03.md
Scale to dev 700 + test 700 recall pairs and 3,000-name panels (dev, test); edge cases (single-token, very short, long organization names, collisions); near-duplicate checks; collision and weak-alias sets built separately.
- **The test set is built once and scored once** (D-007). `make_pairs.py` is dev-only on purpose (`split == "dev"` is hard-coded); building test needs a deliberate, reviewed change, and nothing may be tuned on it.
- Weak-alias 'confirm-only' set is still to be built (the datasheet lists it as TODO).
- Known gaps to look at here: `common_name_fp` has no organization queries; org aliases that differ only by legal form can land in `alias` or `spelling_variant`; near-duplicate pairs (same entity, near-identical query) are not yet checked.
- Per-category claims need at least 100 pairs; `native_alias` persons alone are 58 dev seeds, so report persons and organizations together or say so.

## Questions to ask the owner (open items)
1. Gate 1 leftovers: OSS target, Modal billing evidence (`docs/week1/GATE1_CHECKLIST.md`).
2. Test-set build: confirm that Day 15 may add a test-split build to `make_pairs.py` (a change to a dev-only guard).
3. The Case B rule has a 3-point band below the detectable effect (4 points): fine to leave as pre-registered?
4. Later (by Day 30, no need now): code license, blog platform, GPU price check.

## Suggested first prompt for the next session
> Read `docs/NEXT_SESSION.md` and the files it lists, run the first commands, and confirm the tests pass (63), the coverage script prints 17,556 seeds, and `make pairs` leaves no diff. Then ask me the open questions at the bottom of that file. After that, do the Day 15 task from `docs/weeks/WEEK03.md`. Keep ponytail mode, explain what you do, and commit and push when done.

## Gotchas
- Parsing the 110 MB XML takes about 5 s per `load_seeds()` call; the unit tests use a tiny synthetic XML and do not need Git LFS.
- `scripts/power_check.py` takes about 10 minutes; do not run it in the foreground of a short timeout.
- `python -m pytest` runs with coverage on by default (`pyproject.toml`).
- Ponytail: no new abstractions beyond what the day needs; comments say why, not what.
- Do not rerun the design councils; their conclusions are in DECISIONS.md.
- Keep `docs/CODE_STATUS.md` current with every code change (rows, flowcharts, test count).

# Next session: start here (Day 10)

Branch: `claude/elegant-shannon-wkxdig`. Read, in order: `CLAUDE.md` (auto-loaded), this file, `docs/PROJECT_PLAN.md` (§5 ledger), `docs/GATES.md`, `docs/DECISIONS.md` (D-005 to D-012), `docs/weeks/WEEK02.md`, `data/README.md`. Skip everything else until needed.

## First commands
```
git pull origin claude/elegant-shannon-wkxdig && git lfs pull   # sdn_enhanced.xml is Git LFS (110 MB)
pip install -e ".[dev]" && python -m pytest -q                   # expect 19 passing, no LFS needed
python scripts/perturb_coverage.py --seed 0                      # needs the XML; ~10 s; expect 17,556 seeds
```

## Where we are (Day 9 done)
- **One data source:** the Treasury OFAC enhanced XML (`data/raw/treasury/sdn_enhanced.xml`, public domain). The legacy Treasury CSVs sit next to it but no code reads them. The earlier third-party copy was retired (D-006).
- **Code:** `src/atlas/seeds.py` (`load_seeds()` reads the XML; `rng_for`), `src/atlas/perturb.py` (exact, transliteration, spelling_variant + legal-form table), `scripts/perturb_coverage.py`. Seed shape: `{id, name, schema ("Person"|"Organization"), aliases (strong, all scripts), weak_aliases (OFAC isLowQuality), name_parts [(type, value)]}`.
- **Real numbers (seed 0, 2026-10-15 file):** 17,556 seeds (7,516 Person, 10,040 Organization); 4,838 have a native-script alias; 10,950 have strong aliases; 2,603 have weak aliases; 768 people have Patronymic/Matronymic parts. Qualifying entries: exact 17,556, transliteration 4,838, spelling_variant 11,962.
- **Decided:** gate rules (D-008), eval design (D-007), SFT/judge design (D-009), schedule/OSS/outreach (D-010), headline (D-011), budget (D-005), single data source and release shape (D-006).
- **Cleaning already done in the loader:** about 1,500 Arabic names arrived wrapped in invisible bidi-control characters (U+202B/U+202C); they are stripped. U+200C (Persian zero-width non-joiner) is kept. Three person names contain a comma ("Jr.") and are correct as listed.
- **Not yet confirmed (D-012):** weak aliases held out of the headline positives.

## Day 10 task (5 h): see WEEK02.md
1. **Entity-level split** 70/15/15, seed 0 -> `data/splits/split_v1.csv` (id and split only). Cluster entities that share a name or alias into one unit first; check how many clusters there are.
2. **Seed audit script:** duplicates, odd names, entities with no aliases, per-split counts; record in `data/README.md`.
3. Look at ~30 real outputs per existing perturbation and list defects. Known defect: the `a\b` -> `ah` rule fires on surnames (e.g. `CASANOVA` -> `CASANOVAH`); fix on Day 11 by using `name_parts` so given-name rules touch only the First Name part.
4. Tests: same seed gives the same split; split keeps clusters together.
Acceptance: one command regenerates the split; identical on rerun; counts logged.

## Questions to ask the owner at the start
1. **Confirm (needed for Day 10):** weak aliases (OFAC `isLowQuality`) are held out of the headline positives and reported as a separate 'confirm-only' set?
2. Gate 1 leftovers: is the OSS target chosen, is Modal billing evidence recorded, was the smoke test run? (`docs/week1/GATE1_CHECKLIST.md`)
3. Later (by Day 30, no need now): code license, blog platform, GPU price check.

## Suggested first prompt for the next session
> Read `docs/NEXT_SESSION.md` and the files it lists, run the first commands, and confirm the tests pass and the coverage script prints 17,556 seeds. Then ask me the questions at the bottom of that file. I confirm/decline the weak-alias hold-out as: [yes/no]. After that, do the Day 10 task from `docs/weeks/WEEK02.md`. Keep ponytail mode, explain what you do, and commit and push when done.

## Gotchas
- Parsing the 110 MB XML takes about 5 s per `load_seeds()` call; the unit tests use a tiny synthetic XML and do not need Git LFS.
- Ponytail: no new abstractions beyond what the day needs; comments say why, not what.
- Do not rerun the design councils; their conclusions are in DECISIONS.md.

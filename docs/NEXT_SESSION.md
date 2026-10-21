# Next session: start here (Day 12)

Branch: `claude/exciting-gauss-ri8t02` (the session's designated branch; the older hand-off named `claude/elegant-shannon-wkxdig`, which is merged into `main`). Read, in order: `CLAUDE.md` (auto-loaded), this file, `docs/CODE_STATUS.md` (what the code does now, with flowcharts), `docs/PROJECT_PLAN.md` (§5 ledger), `docs/GATES.md`, `docs/DECISIONS.md` (D-005 to D-012), `docs/weeks/WEEK02.md`, `data/README.md`, `docs/week2/DAY11_REVIEW.md`. Skip everything else until needed.

## First commands
```
git pull origin claude/exciting-gauss-ri8t02 && git lfs pull   # sdn_enhanced.xml is Git LFS (110 MB)
pip install -e ".[dev]" && python -m pytest -q                   # expect 36 passing, no LFS needed
python scripts/perturb_coverage.py --seed 0                      # needs the XML; ~10 s; expect 17,556 seeds
```

## Where we are (Day 11 done)
- **Day 10:** entity-level split `data/splits/split_v1.csv` (70/15/15, seed 0, byte-identical on rerun); seed audit in `data/README.md`; defect review in `docs/week2/DAY10_DEFECT_REVIEW.md`.
- **Day 11:** `alias`, `typo`, `partial`, and `common_name_fp` (persons; with `collisions` for the flag). Day 10 defects fixed: no-op legal swaps, lowercased capitals, the `a\b` surname rule, mixed-script "transliteration", and the `oh`/`uh` rule. See `docs/week2/DAY11_REVIEW.md`.
- **Qualifying seeds (seed 0, 17,556 seeds):** exact 17,556, transliteration 4,702, spelling_variant 10,529, alias 7,692, typo 17,432, partial 14,981, common_name_fp 7,509 (8 collisions).
- **Decided:** gate rules (D-008), eval design (D-007), SFT/judge design (D-009), schedule/OSS/outreach (D-010), headline (D-011), budget (D-005), single data source and release shape (D-006).
- **Confirmed by the owner:** weak aliases held out of the headline positives (D-007, D-012a).
- **Gate 1 (owner, Day 10):** smoke test run; OSS target not chosen; Modal billing not recorded.
- **Not merged to `main`:** three serving fixes on `claude/relaxed-cerf-gryqk8` (transformers pin, redirect handling, dashboard-URL hint). Decision pending with the owner.

## Day 12 task (5 h): see WEEK02.md
**Pair builder:** recall sets and a negatives panel from dev seeds, a manifest (seed, counts, code and data hashes), and `make pairs`. First 200 dev pairs and a 1,000-name panel prototype.
- Store `collision` and the colliding ids on each pair (use `perturb.collisions`); collision pairs are held out of the headline metrics (taxonomy, "Collisions").
- Dev split only (`data/splits/split_v1.csv`, `split == "dev"`). The test set is not touched.
- Hard negatives (same surname, different given name) come from `common_name_fp`-style draws; controls are random pairs.

Acceptance: one command makes the pairs; identical on rerun; manifest records seed, counts and hashes.

## Questions to ask the owner (open items)
1. Gate 1 leftovers: OSS target, Modal billing evidence (`docs/week1/GATE1_CHECKLIST.md`).
2. Whether to port the three serving fixes from `claude/relaxed-cerf-gryqk8` to `main`.
3. Day 10 defect 5: keep listed non-Latin aliases that are a different given name or a translated trade name, or drop them from `transliteration`?
4. Later (by Day 30, no need now): code license, blog platform, GPU price check.

## Suggested first prompt for the next session
> Read `docs/NEXT_SESSION.md` and the files it lists, run the first commands, and confirm the tests pass (36) and the coverage script prints 17,556 seeds. Then ask me the open questions at the bottom of that file. After that, do the Day 12 task from `docs/weeks/WEEK02.md`. Keep ponytail mode, explain what you do, and commit and push when done.

## Gotchas
- Parsing the 110 MB XML takes about 5 s per `load_seeds()` call; the unit tests use a tiny synthetic XML and do not need Git LFS.
- `python -m pytest` runs with coverage on by default (`pyproject.toml`).
- Ponytail: no new abstractions beyond what the day needs; comments say why, not what.
- Do not rerun the design councils; their conclusions are in DECISIONS.md.
- Keep `docs/CODE_STATUS.md` current with every code change (rows, flowcharts, test count).

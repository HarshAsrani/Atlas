# Week 2 (Days 8-14, 29 h): eval foundation

**Goal:** a reproducible pipeline from public lists to labeled pairs, the stats tooling, and a pre-registered Gate 2.

| Day | Task | h | Status |
|---|---|---|---|
| 8 | Sources acquired (Treasury CSVs and enhanced XML), terms recorded in `data/README.md` | 3 | done |
| 9 | Seeds loader, exact / transliteration / spelling_variant, tests, coverage script; Day 9 follow-up: loader moved to the Treasury XML (strong/weak aliases, name parts, bidi cleanup), single data source (D-006) | 5 | done |
| 10 | **Entity-level split** 70/15/15, seed 0, written to `data/splits/split_v1.csv` (ids and split only); entities that share a name or alias are clustered into one unit before splitting (check how many such clusters exist). **Seed audit script:** duplicates, odd names, entities with no aliases, per-split counts; record in `data/README.md`. Look at ~30 real outputs per existing perturbation and list defects (known: the `a`->`ah` rule hits surnames, e.g. CASANOVAH). Tests: same seed gives the same split | 5 | done: `data/splits/split_v1.csv`, audit in `data/README.md`, defect list in `docs/week2/DAY10_DEFECT_REVIEW.md`; weak-alias hold-out confirmed by owner |
| 11 | Remaining perturbations: **alias** (strong, Latin, not a respelling), **common_name_fp** (name-part aware; collision check against the whole list; collision flag), **typo**, **partial** (drop middle name or patronymic/matronymic via name parts, drop legal form or `&`/`and`, reorder). Verify spelling_variant rules on ~300 generated names; use `name_parts` so given-name rules touch only the First Name part; drop bad rules | 5 | done: all four categories built, Day 10 defects fixed, 300-name rule check, 36 tests; see `docs/week2/DAY11_REVIEW.md` |
| 12 | **Pair builder:** recall sets + negatives panel (hard negatives and controls) from dev seeds, manifest (seed, counts, code and data hashes), `make pairs`. First 200 dev pairs + 1,000-name panel prototype | 5 | done: `pairs.py`, `make pairs`, prototype in `data/pairs/`; full size (700 / 3,000) also builds, 100 per category; D-014 |
| 13 | **Stats module:** cluster bootstrap by entity, paired difference, recall at fixed FPR, precision at prevalence, latency CI; tests | 4 | done: `stats.py` (9 tests), `baselines.py` (Jaro-Winkler, `rapidfuzz`) |
| 14 | **Power check** on the prototype -> lock Gate 2 thresholds (D-008); datasheet skeleton; pre-register Gate 2 in GATES.md; week close | 2 | done: smallest detectable gain 4 points, thresholds unchanged (D-008); design locked in GATES.md; `docs/DATASHEET.md` skeleton |

**Exit:** split file committed; 200 dev pairs and a panel prototype reproducible with one command; stats module tested; power check logged.
**Open at start:** confirm the weak-alias hold-out (D-012). Confirmed by the owner on Day 10.
**Week closed (Day 14):** all exit items met; hours were not tracked per day. Added beyond the plan: `native_alias` category (D-013), the Day 10/11 defect fixes, `docs/CODE_STATUS.md`.
**Cut order if slipping:** datasheet skeleton to Week 3; panel prototype shrinks to 500 names.

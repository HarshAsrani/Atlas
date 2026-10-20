# Week 2 (Days 8-14, 29 h): eval foundation

**Goal:** a reproducible pipeline from public lists to labeled pairs, the stats tooling, and a pre-registered Gate 2.

| Day | Task | h | Status |
|---|---|---|---|
| 8 | Sources acquired (Treasury CSVs + enhanced XML, OpenSanctions CSV), licenses and attribution in `data/README.md` | 3 | done |
| 9 | Seeds loader, exact / transliteration / spelling_variant, tests, coverage script | 5 | done |
| 10 | **Treasury seed table.** Parse `sdn_enhanced.xml` into `data/processed/seeds.jsonl` (id, type, primary Latin name, first/middle/last parts, aliases with script, alias type, `isLowQuality`). Validation against OpenSanctions is already done (D-006: 99.7% match, 98.8% alias coverage); record the parsed counts, then **retire OpenSanctions** (remove the file, drop it from `perturb_coverage.py`, delete `scripts/validate_xml_vs_opensanctions.py`) once the owner confirms (D-012). **Entity-level split** 70/15/15, seed 0, aliases of one entity together, committed as `data/splits/split_v1.csv`. Port `perturb.py` to the new seed shape (strong aliases only; non-Latin aliases from translations; name parts incl. Patronymic/Matronymic) | 5 | |
| 11 | Remaining perturbations: **alias** (strong, Latin, not a respelling), **common_name_fp** (name-part aware; collision check against the whole list; collision flag), **typo**, **partial** (drop middle name or patronymic/matronymic via name parts, drop legal form or `&`/`and`, reorder). Verify spelling_variant rules on ~300 generated names and drop bad rules | 5 | |
| 12 | **Pair builder:** recall sets + negatives panel (hard negatives and controls) from dev seeds, manifest (seed, counts, code and data hashes), `make pairs`. First 200 dev pairs + 1,000-name panel prototype | 5 | |
| 13 | **Stats module:** cluster bootstrap by entity, paired difference, recall at fixed FPR, precision at prevalence, latency CI; tests | 4 | |
| 14 | **Power check** on the prototype -> lock Gate 2 thresholds (D-008); datasheet skeleton; pre-register Gate 2 in GATES.md; week close | 2 | |

**Exit:** split file committed; 200 dev pairs and a panel prototype reproducible with one command; stats module tested; power check logged.
**Open at start:** confirm Treasury XML as primary source and the weak-alias hold-out (D-012).
**Cut order if slipping:** datasheet skeleton to Week 3; panel prototype shrinks to 500 names.

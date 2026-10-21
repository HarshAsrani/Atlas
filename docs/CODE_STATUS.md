# Atlas: current code status

What the code on this branch does today, what it can do, and what it cannot yet do. It describes the code, not the plan (for the plan see [PROJECT_PLAN.md](PROJECT_PLAN.md)).

**Last verified:** commit `21f0579` (Day 10), 2026-10-21. 25 tests pass; `ruff check` and `ruff format --check` pass; coverage ~97% on `src/atlas` (`modal_app.py` is excluded, see below).

**Keep this file current:** when a function, script, input or output changes, update its row here in the same commit.

---

## 1. What the system does today, in one line

It reads the US Treasury OFAC enhanced SDN XML, turns each listed Person or Organization into a seed record, and can generate three kinds of perturbed query names from each seed. It also splits the seeds into train/dev/test by entity, and can send a prompt to a vLLM endpoint on Modal and check its latency.

It does **not** yet build eval pairs, score any system, or make a screening decision.

```
data/raw/treasury/sdn_enhanced.xml (Git LFS, 110 MB)
        │  load_seeds()                        src/atlas/seeds.py
        ▼
seeds: list of dicts (17,556)
        ├─ clusters() / assign_splits()        src/atlas/split.py
        │      └─ data/splits/split_v1.csv  (id, split)
        └─ CATEGORIES[...](seed, rng)          src/atlas/perturb.py
               └─ (query, detail) or None      -> (pair builder: NOT BUILT)

vLLM on Modal (serve)                          src/atlas/serving/modal_app.py
        ▲ POST /v1/chat/completions
        └─ query() + evaluate()                src/atlas/smoke.py -> scripts/smoke_test.py
```

---

## 2. Library modules (`src/atlas/`)

### `seeds.py`: the seed list (the "list side" of every pair)

| Function | Inputs | Outputs | Notes |
|---|---|---|---|
| `load_seeds(path=DEFAULT_XML)` | path to the OFAC enhanced XML | `list[dict]`, sorted by `id` | Streams the XML, ~4-5 s for 17,556 seeds. Keeps `Individual` (`Person`) and `Entity` (`Organization`); skips vessels and aircraft. Raises if the file is missing (no fallback). |
| `rng_for(seed, entry_id, category)` | ints/strings | `random.Random` | Deterministic per (seed, entry, category), via a string seed (SHA-512), stable across runs and machines. |

Seed dict shape:

| Key | Type | Meaning |
|---|---|---|
| `id` | str | OFAC entity id |
| `name` | str | Primary Latin name. People are `First LAST` |
| `schema` | `"Person"` or `"Organization"` | |
| `aliases` | list[str] | Strong aliases plus native-script translations (all scripts), de-duplicated case-insensitively |
| `weak_aliases` | list[str] | OFAC `isLowQuality` aliases (nicknames) |
| `name_parts` | list[(type, value)] | Primary Latin name split into First/Middle/Last/Patronymic/Matronymic parts |

Cleaning done here: invisible bidi controls (U+202A-U+202E, U+2066-U+2069, U+200E/F) are removed from every name. The zero-width non-joiner (U+200C) is kept.

Counts on the 2026-10-15 file: 7,516 Person, 10,040 Organization; 4,838 seeds with a native-script alias; 10,950 with strong aliases; 2,603 with weak aliases; 768 people with Patronymic/Matronymic parts.

### `perturb.py`: query-name generators

Shared contract: `fn(seed, rng) -> (query, detail) | None`. `None` means "this seed cannot produce this category". `detail` is a short string kept for the datasheet. All randomness comes from `rng`.

| Function | Category | Inputs | Output | Qualifying seeds (17,556) |
|---|---|---|---|---|
| `exact(seed, rng)` | exact (label 1) | seed | name with only case changed: `same`, `upper` or `lower` | 17,556 |
| `transliteration(seed, rng)` | transliteration (label 1) | seed with a Latin name | a listed non-Latin alias, detail `listed non-Latin alias`. No generated transliterations | 4,838 |
| `spelling_variant(seed, rng)` | spelling_variant (label 1) | seed | a listed near-identical alias (`listed alias`), else a legal-form swap for orgs (`legal form ...`), else a spelling rule on a person's name (`rule ...`) | 11,962 |
| `swap_legal_form(seed, rng)` | helper | seed with a legal form | the name with one legal form rewritten to an equivalent, or `None` | used by spelling_variant |
| `legal_form_spans(tokens)` | helper | list of tokens | `(start, end, group)` for each legal form found | |
| `is_latin(text)` | helper | str | `True` if every letter is Latin (digits and punctuation ignored) | |
| `CATEGORIES` | registry | | `{"exact", "transliteration", "spelling_variant"}` | |

Data tables inside this file: `LEGAL_FORM_GROUPS` (34 groups, hand-picked), `ANY_TOKEN_RULES` and `GIVEN_NAME_RULES` (11 and 3 spelling rules), `ALIAS_MIN_SIMILARITY = 0.9`.

**Not implemented:** `alias`, `common_name_fp`, `typo`, `partial` (Week 2 Days 11+), and the 12 attacker strategies (Week 3+).

### `split.py`: entity-level train/dev/test split (D-007)

| Function | Inputs | Outputs | Notes |
|---|---|---|---|
| `clusters(seeds)` | seeds | `{id: root_id}` | Entities that share a normalized name or alias (strong or weak) are one cluster. Root = lowest id in the cluster, so the result does not depend on input order. |
| `assign_splits(seeds, seed)` | seeds, int | `{id: "train" | "dev" | "test"}` | Clusters are ordered by a seeded key, then cut at 70% and 85% of the running entity count. Whole clusters only. |

Normalization for "shared": casefold, then keep only `\w+` tokens joined by spaces. So `Acme, Ltd.` and `ACME LTD` match.

### `smoke.py`: Gate 1 endpoint check

| Function | Inputs | Outputs | Notes |
|---|---|---|---|
| `query(base_url, model, prompt, timeout_s=300)` | URL, model name, prompt | `(status_code, elapsed_s, text)` | One POST to `/v1/chat/completions`, `max_tokens=32`, `temperature=0`. Text is empty unless HTTP 200. Does **not** follow redirects (see section 6). |
| `evaluate(status_code, elapsed_s, text, limit_s)` | numbers and text | `SmokeResult(ok, status_code, elapsed_s, text, reason)` | Pure pass/fail: fails on non-200, empty text, or elapsed over `limit_s`. |
| `SmokeResult` | | frozen dataclass | |
| `MAX_RESPONSE_SECONDS = 2.0` | | | Gate 1 limit for a warm request |

### `serving/modal_app.py`: vLLM on Modal (Gate 1)

| Item | Value |
|---|---|
| Deploy | `make deploy` (`modal deploy src/atlas/serving/modal_app.py`) |
| Model | `Qwen/Qwen2.5-1.5B-Instruct` |
| Input | HTTP `POST /v1/chat/completions` (OpenAI-compatible) |
| Output | OpenAI-style completion JSON |
| GPU | L4, `min_containers=0` (no warm GPU, D-001), scales to zero after 120 s |
| Concurrency | 16 requests per container |
| Pins | `vllm==0.8.5`, `huggingface_hub[hf_transfer]`; the model cache is a Modal volume `atlas-hf-cache` |
| Limits | `--max-model-len 2048`, `--gpu-memory-utilization 0.85` |

**Not verified in this repo.** The file says the pins are unverified. The owner confirmed the Gate 1 smoke run was done (see `docs/week1/GATE1_CHECKLIST.md`), but the output numbers are not recorded here. The coverage config excludes this file, so tests do not cover it.

---

## 3. Scripts (`scripts/`)

| Script | Command | Inputs | Outputs | Status |
|---|---|---|---|---|
| `perturb_coverage.py` | `python scripts/perturb_coverage.py --seed 0` | XML (default path), `--seed`, `--examples` | Prints the seed count, then for each category the number of qualifying seeds and random examples | Works. Prints 17,556 seeds |
| `make_split.py` | `python scripts/make_split.py --seed 0` | XML, `--seed`, `--out` (default `data/splits/split_v1.csv`) | CSV with `id,split` for every seed. Prints counts, cluster stats and SHA-256 of the XML and the CSV | Works. Rerun is byte-identical |
| `seed_audit.py` | `python scripts/seed_audit.py` | XML, split CSV, `--examples` | Read-only report: duplicate ids, shared names, odd names, entities with no aliases, per-split counts | Works. Numbers are in `data/README.md` |
| `smoke_test.py` | `python scripts/smoke_test.py --url URL [--model M] [--limit S]` | Endpoint base URL | One warm-up request (time printed, not gated) then one timed request. Prints PASS or FAIL. Exit 0 pass, 1 fail | Works on main. The owner confirmed a smoke run was done (Day 10); output not recorded here |
| `Makefile` | `make install / lint / format / test / check / deploy / smoke` | `ATLAS_URL` for `smoke` | | Works |

---

## 4. Data files

| File | What | Produced by | Tracked |
|---|---|---|---|
| `data/raw/treasury/sdn_enhanced.xml` | OFAC enhanced XML, 2026-10-15 | Downloaded by hand | Git LFS (`git lfs pull`) |
| `data/raw/treasury/sdn.csv`, `alt.csv`, `sdn_comments.csv` | Legacy OFAC CSVs | Downloaded by hand | Git, not read by code (cross-check only) |
| `data/splits/split_v1.csv` | 17,556 rows: `id`, `split` (12,289 train / 2,634 dev / 2,633 test) | `make_split.py --seed 0` | Git |

Hashes of the current files are in `data/README.md`.

---

## 5. Tests (`tests/`, 25 pass)

| File | Covers |
|---|---|
| `test_perturb.py` (13 tests) | `is_latin`, `exact`, `transliteration`, `spelling_variant` (listed alias, rules, given-name rules on first token only, orgs use legal forms), legal-form swaps (equivalence, never mixes entity types, keeps case and commas), `load_seeds` on a small synthetic XML |
| `test_smoke.py` (6 tests) | `evaluate` pass, slow, HTTP error, empty text; `query` parses a fake response and handles a 503 |
| `test_split.py` (6 tests) | Same seed gives the same split and other seeds differ; input order does not matter; shared names and aliases stay in one split; chains form one cluster; case and punctuation match; 70/15/15 within 2 points on 4,000 synthetic entities |

Tests use synthetic data, so they run without Git LFS. Coverage of `src/atlas` is ~97%. `modal_app.py` is excluded in `pyproject.toml`.

CI (`.github/workflows/ci.yml`): `pip install -e ".[dev]"`, `ruff check .`, `ruff format --check .`, `pytest`.

---

## 6. Known defects and gaps

**Perturbation defects** (found on train samples; fixes planned for Day 11, full list in [week2/DAY10_DEFECT_REVIEW.md](week2/DAY10_DEFECT_REVIEW.md)):

1. 470 of 8,387 spelling variants change nothing after normalization (legal-form dot or comma swaps such as `INC` → `INC.`).
2. 29 rule rewrites lowercase a capitalized first token (`Khalifa` → `halifa`).
3. The `a\b` → `ah` rule hits surnames (`CASANOVA` → `CASANOVAH`).
4. 175 "transliteration" aliases mix scripts (Latin letters inside Cyrillic), so they test homoglyphs, not transliteration.
5. Some listed non-Latin aliases are a different given name or a translated trade name.

**Known shortcuts in the code** (marked `shortcut:` in the source): transliteration uses only aliases the list already has; given-name rules assume the first token is the given name (wrong for Chinese and Korean order); legal-form groups are hand-picked.

**Serving gaps on `main`:**
- `smoke.query` does not follow redirects. Modal returns 303 for requests over 150 s (cold start), so a cold request can fail on `main`.
- The vLLM pin is not verified on `main`. The `relaxed-cerf` branch pins `transformers<5` because `vllm 0.8.5` crashes with `transformers` 5.
- `smoke_test.py` on `main` does not catch a dashboard URL pasted by mistake.

These three fixes exist on branch `claude/relaxed-cerf-gryqk8` and are not on `main`. Porting them is a separate decision.

---

## 7. What it can and cannot do

**Can do today**
- Load all 17,556 Person and Organization seeds from the OFAC XML, with aliases, weak aliases and name parts.
- Generate `exact`, `transliteration` and `spelling_variant` query names for the seeds that qualify, deterministically for a given seed.
- Split the seeds into train, dev and test by entity, reproducibly, and check that the split holds.
- Audit the seed list and report counts.
- Query an OpenAI-compatible endpoint, time it, and pass or fail it against 2 s.

**Cannot do yet**
- Build eval pairs (query, list entry, label), or the recall sets (700 pairs each for dev and test) or the negatives panels (3,000 names each).
- Generate the other four perturbation categories (`alias`, `common_name_fp`, `typo`, `partial`).
- Run any attacker strategy (0 of 12).
- Compute metrics: recall at fixed FPR, cluster bootstrap CIs, precision at prevalence (the stats module is Week 2 Day 13).
- Run a baseline (Jaro-Winkler, fine-tuned encoder, 1.5B zero-shot, frontier API).
- Train or run any model. The only model call in the repo is the Qwen smoke test.
- Make a screening decision, or serve the three-layer system.
- Produce a datasheet or a dataset release.

---

## 8. Unit of record for changes

Each change should leave three things current: the module row in section 2, the test count in section 5, and the "Last verified" line at the top.

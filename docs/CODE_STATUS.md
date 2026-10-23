# Atlas: current code status

What the code on this branch does today, what it can do, and what it cannot yet do. It describes the code, not the plan (for the plan see [PROJECT_PLAN.md](PROJECT_PLAN.md)).

**Last verified:** Day 12 working tree on branch `claude/exciting-gauss-ri8t02` (2026-10-23). 38 tests pass; `ruff check` and `ruff format --check` pass; `scripts/perturb_coverage.py --seed 0` prints 17,556 seeds.

**Keep this file current:** when a function, script, input or output changes, update its row and its flowchart here in the same commit.

---

## 1. What the system does today

It reads the US Treasury OFAC enhanced SDN XML, turns each listed Person or Organization into a seed record, and can generate seven kinds of perturbed query names (plus `common_name_fp`) from each seed. It splits the seeds into train, dev and test by entity, and can send a prompt to a vLLM endpoint on Modal and check its latency.

It does **not** yet build eval pairs, score any system, or make a screening decision.

```mermaid
flowchart LR
    XML[("OFAC enhanced XML<br/>Git LFS, 110 MB")] --> LS["load_seeds()<br/>seeds.py"]
    LS --> SEEDS[/"17,556 seed dicts<br/>sorted by id"/]
    SEEDS --> SPLIT["clusters() + assign_splits()<br/>split.py"]
    SPLIT --> CSV[("data/splits/split_v1.csv<br/>id, split")]
    SEEDS --> GEN["CATEGORIES[name](seed, rng)<br/>and make_common_name_fp(seeds)<br/>perturb.py"]
    GEN --> OUT[/"(query, detail) or None"/]
    OUT -. "not built yet (Day 12)" .-> PAIRS["pair builder<br/>NOT BUILT"]
    EP["vLLM on Modal<br/>modal_app.py"] <-- "POST /v1/chat/completions" --> SMOKE["query() + evaluate()<br/>smoke.py"]
    SMOKE --> SCRIPT["scripts/smoke_test.py"]
```

---

## 2. Flowcharts

### 2.1 Loading seeds (`seeds.load_seeds`)

```mermaid
flowchart TD
    A["load_seeds(path)"] --> B["stream XML entities<br/>ET.iterparse"]
    B --> C{"entityType"}
    C -- "Vessel / Aircraft" --> SKIP["skip"]
    C -- "Individual" --> P["schema = Person"]
    C -- "Entity" --> O["schema = Organization"]
    P --> D["for each name and translation"]
    O --> D
    D --> E{"primary and Latin?"}
    E -- yes --> F["name, name_parts"]
    E -- no --> G{"isLowQuality?"}
    G -- yes --> W["weak_aliases"]
    G -- no --> S["aliases"]
    S --> NN{"inside the primary name element<br/>and not Latin?"}
    NN -- yes --> NA["also native_names"]
    NN -- no --> H
    NA --> H["strip bidi controls, dedupe"]
    F --> H
    W --> H
    H --> I{"name found?"}
    I -- no --> SKIP
    I -- yes --> J["sorted by id"]
```

### 2.2 Entity split (`split.assign_splits`)

```mermaid
flowchart TD
    A["seeds"] --> B["union-find: link entities<br/>that share norm_key of name, alias or weak alias"]
    B --> C["root = lowest id in cluster"]
    C --> D["order clusters by rng_for(seed, root, 'split')"]
    D --> E["midpoint = (entities so far + half this cluster) / total"]
    E --> F{"midpoint"}
    F -- "< 0.70" --> TR["train"]
    F -- "< 0.85" --> DV["dev"]
    F -- "otherwise" --> TE["test"]
    TR --> G["every member gets the cluster's split"]
    DV --> G
    TE --> G
```

### 2.3 Category dispatch (which function answers which seed)

```mermaid
flowchart TD
    S["seed"] --> EX["exact: always, one of same / upper / lower"]
    S --> TL{"Latin primary name and a one-script<br/>native_names entry (primary name in another script)?"}
    TL -- yes --> TLO["transliteration: that entry"]
    TL -- no --> TLN["None"]
    S --> NAL{"Latin primary name and a one-script strong<br/>non-Latin alias that is not in native_names?"}
    NAL -- yes --> NALO["native_alias: that alias"]
    NAL -- no --> NALN["None"]
    S --> AL{"Latin alias that is not a respelling of the name?"}
    AL -- yes --> ALO["alias: that alias"]
    AL -- no --> ALN["None"]
    S --> SP["spelling_variant: see 2.4"]
    S --> TY["typo: see 2.5"]
    S --> PA["partial: see 2.6"]
    S --> CN["common_name_fp: see 2.7"]
```

### 2.4 spelling_variant

```mermaid
flowchart TD
    A["seed"] --> B{"Latin primary name?"}
    B -- no --> N1["None"]
    B -- yes --> C{"listed Latin respelling alias?<br/>same token count, similarity >= 0.9"}
    C -- yes --> L["random one: listed alias"]
    C -- no --> D{"schema"}
    D -- Organization --> E{"legal form with a different-key writing?"}
    E -- yes --> F["swap it: legal form 'X'->'Y'"]
    E -- no --> N2["None"]
    D -- Person --> G["options = every token x rule that matches<br/>any-token rules everywhere,<br/>given-name rules only on First Name tokens"]
    G --> H{"any option?"}
    H -- no --> N3["None"]
    H -- yes --> I["pick one uniformly, keep match case, rule"]
```

### 2.5 typo

```mermaid
flowchart TD
    A["seed"] --> B{"Latin and at least 5 characters?"}
    B -- no --> N["None"]
    B -- yes --> C["half the time: first letter protected<br/>edits = 1 or 2, capped at 15% of length"]
    C --> D["pick a letter (not a protected one)"]
    D --> E{"operation"}
    E -- swap --> F["swap with next letter<br/>(if there is one, else double)"]
    E -- drop --> G["remove it"]
    E -- double --> H["repeat it"]
    E -- "wrong key" --> K["replace with a row neighbour"]
    F --> I{"more edits?"}
    G --> I
    H --> I
    K --> I
    I -- yes --> D
    I -- no --> J{"query differs from name?"}
    J -- yes --> OUT["query, 'N edit(s): ...'"]
    J -- no --> N
```

### 2.6 partial

```mermaid
flowchart TD
    A["seed"] --> B{"schema"}
    B -- Person --> C["options:<br/>drop each Middle, Patronymic or Matronymic part<br/>(keep 2+ tokens)<br/>reorder: Surname, Given"]
    B -- Organization --> D["options: drop each legal form or &/and<br/>(keep something left)"]
    C --> E{"any option?"}
    D --> E
    E -- no --> N["None"]
    E -- yes --> F["pick one uniformly"]
```

### 2.7 common_name_fp and collisions

```mermaid
flowchart TD
    A["make_common_name_fp(seeds)<br/>built once: all Person Last Names"] --> B["per seed: given name = First Name part"]
    B --> C{"Person with a First Name?"}
    C -- no --> N["None"]
    C -- yes --> D["draw a surname (up to 5 tries)"]
    D --> E{"given + surname equals the seed's own name or alias?"}
    E -- yes --> D
    E -- no --> Q["query = given + surname, label 0 for this seed"]
    Q --> F["collisions(index, query, seed_id)"]
    F --> G{"other listed entries with the same key?"}
    G -- yes --> FL["ids returned: pair flagged collision (Day 12 holds it out)"]
    G -- no --> OK["no flag"]
```

### 2.8 Gate 1 smoke test (`scripts/smoke_test.py`)

```mermaid
sequenceDiagram
    participant T as smoke_test.py
    participant Q as smoke.query
    participant M as vLLM on Modal
    T->>Q: warm-up prompt (cold start allowed, not gated)
    Q->>M: POST /v1/chat/completions
    M-->>Q: 200 + completion
    Q-->>T: status, elapsed, text
    T->>Q: timed prompt
    Q->>M: POST /v1/chat/completions
    M-->>Q: 200 + completion
    Q-->>T: status, elapsed, text
    T->>T: evaluate(status, elapsed, text, 2.0 s)
    T-->>T: print PASS or FAIL, exit 0 or 1
```

### 2.9 Scripts and what they read and write

```mermaid
flowchart LR
    XML[("sdn_enhanced.xml")] --> PC["perturb_coverage.py<br/>prints counts + examples"]
    XML --> MS["make_split.py"]
    XML --> SA["seed_audit.py<br/>read-only report"]
    XML --> NC["native_script_check.py<br/>needs the analysis extra"]
    MS --> CSV[("split_v1.csv")]
    CSV --> SA
    URL[("endpoint URL")] --> ST["smoke_test.py"]
```

---

## 3. Library modules (`src/atlas/`)

### `seeds.py`: the seed list (the "list side" of every pair)

| Function | Inputs | Outputs | Notes |
|---|---|---|---|
| `load_seeds(path=DEFAULT_XML)` | path to the OFAC enhanced XML | `list[dict]`, sorted by `id` | Streams the XML, ~4-5 s for 17,556 seeds. Keeps `Individual` (`Person`) and `Entity` (`Organization`); skips vessels and aircraft. Raises `FileNotFoundError` if the file is missing (no fallback). |
| `norm_key(text)` | str | str | Casefold, keep `\w+` tokens, join with single spaces. The one definition of "same name", used by the split, collisions and common_name_fp. |
| `name_index(seeds)` | list of seeds | `{norm_key: [ids]}` | Every name and alias of every entity, for collision checks. |
| `rng_for(seed, entry_id, category)` | ints/strings | `random.Random` | Deterministic per (seed, entry, category), via a string seed (SHA-512), stable across runs and machines. |

Seed dict shape:

| Key | Type | Meaning |
|---|---|---|
| `id` | str | OFAC entity id |
| `name` | str | Primary Latin name. People are `First LAST` |
| `schema` | `"Person"` or `"Organization"` | |
| `aliases` | list[str] | Strong aliases plus native-script translations (all scripts), de-duplicated case-insensitively |
| `weak_aliases` | list[str] | OFAC `isLowQuality` aliases (nicknames) |
| `native_names` | list[str] | The primary name's own non-Latin translations: OFAC files them inside the primary `<name>` element, so they are that name in another script. Also present in `aliases` (which is unchanged) |
| `name_parts` | list[(type, value)] | Parts of the name: `First Name`, `Middle Name`, `Last Name`, `Patronymic`, `Matronymic`, `Maiden Name`, `Entity Name` |

Cleaning done here: invisible bidi controls (U+202A-U+202E, U+2066-U+2069, U+200E/F) are removed from every name. The zero-width non-joiner (U+200C) is kept.

Counts on the 2026-10-15 file: 7,516 Person, 10,040 Organization; 4,838 seeds with a native-script alias; 10,950 with strong aliases; 2,603 with weak aliases; 768 people with Patronymic/Matronymic parts.

### `perturb.py`: query-name generators

Shared contract: `fn(seed, rng) -> (query, detail) | None`. `None` means "this seed cannot produce this category". `detail` is a short string kept for the datasheet. All randomness comes from `rng`.

| Function | Category | Inputs | Output | Qualifying seeds (17,556) |
|---|---|---|---|---|
| `exact(seed, rng)` | exact (label 1) | seed | name with only case changed: `same`, `upper` or `lower` | 17,556 |
| `transliteration(seed, rng)` | transliteration (label 1) | seed with a Latin name | one of the primary name's own translations (`native_names`), one script only; detail `primary name in another script`. Organizations are often a translation of meaning, not letter-for-letter (D-013) | 4,265 |
| `native_alias(seed, rng)` | native_alias (label 1) | seed with a Latin name | a strong non-Latin alias OFAC files apart from the primary name, one script only (`listed alias in another script`). Can be a different given name or a trade name | 910 |
| `spelling_variant(seed, rng)` | spelling_variant (label 1) | seed | a listed respelling (`listed alias`), else a legal-form swap for orgs (`legal form ...`), else a spelling rule on a person's name (`rule ...`) | 10,456 |
| `alias(seed, rng)` | alias (label 1) | seed | a listed Latin alias that is not a respelling (`listed alias, different name`) | 7,692 |
| `typo(seed, rng)` | typo (label 1) | seed, Latin, 5+ characters | the name with 1 or 2 keystroke errors, detail gives the operations | 17,432 |
| `partial(seed, rng)` | partial (label 1) | seed | a person with a middle or patronymic part dropped, or reordered `Surname, Given`; an org with a legal form dropped | 14,981 |
| `make_common_name_fp(seeds)` | common_name_fp (label 0) | the whole list, once | a factory: returns `common_name_fp(seed, rng)`, which gives a seed's given name with another listed surname (`given name shared, ...`) | 7,509 |
| `collisions(index, query, seed_id)` | helper | `name_index`, query, id | ids of other listed entries with the same name or alias (flag, not drop) | |
| `swap_legal_form(seed, rng)` | helper | seed with a legal form | the name with one legal form rewritten to a different-key equivalent, or `None` | used by spelling_variant |
| `legal_form_spans(tokens)` | helper | list of tokens | `(start, end, group)` for each legal form found | |
| `is_latin(text)` | helper | str | `True` if every letter is Latin (digits and punctuation ignored) | |
| `CATEGORIES` | registry | | `{exact, transliteration, spelling_variant, alias, native_alias, typo, partial}`. `common_name_fp` is added by the caller, because it needs the list | |

Data tables inside this file: `LEGAL_FORM_GROUPS` (34 groups, hand-picked), `ANY_TOKEN_RULES` (9 rules, including `^moh`/`^muh` only before `am`) and `GIVEN_NAME_RULES` (4 rules, including `a\b` → `ah`), `ALIAS_MIN_SIMILARITY = 0.9`, `KEYBOARD_ROWS`, `MIDDLE_TYPES`.

**Not implemented:** the 12 attacker strategies (Week 3+).

### `split.py`: entity-level train/dev/test split (D-007)

| Function | Inputs | Outputs | Notes |
|---|---|---|---|
| `clusters(seeds)` | seeds | `{id: root_id}` | Entities that share a `norm_key` of a name or alias (strong or weak) are one cluster. Root = lowest id in the cluster, so the result does not depend on input order. |
| `assign_splits(seeds, seed)` | seeds, int | `{id: "train" | "dev" | "test"}` | Clusters are ordered by a seeded key, then cut at 70% and 85% of the running entity count. Whole clusters only. |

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

## 4. Scripts (`scripts/`)

| Script | Command | Inputs | Outputs | Status |
|---|---|---|---|---|
| `perturb_coverage.py` | `python scripts/perturb_coverage.py --seed 0` | XML (default path), `--seed`, `--examples` | Prints the seed count, then for each of the 8 categories the number of qualifying seeds and random examples | Works. Prints 17,556 seeds |
| `make_split.py` | `python scripts/make_split.py --seed 0` | XML, `--seed`, `--out` (default `data/splits/split_v1.csv`) | CSV with `id,split` for every seed. Prints counts, cluster stats and SHA-256 of the XML and the CSV | Works. Rerun is byte-identical |
| `seed_audit.py` | `python scripts/seed_audit.py` | XML, split CSV, `--examples` | Read-only report: duplicate ids, shared names, odd names, entities with no aliases, per-split counts | Works. Numbers are in `data/README.md` |
| `native_script_check.py` | `python scripts/native_script_check.py` (needs `pip install -e ".[analysis]"`) | XML (default path) | A table: how closely romanized Cyrillic matches the Latin name, for the primary name's own translation vs other strong aliases, split by Person and Organization | Works. Deterministic. Numbers in `docs/week2/NATIVE_SCRIPT_ANALYSIS.md` |
| `smoke_test.py` | `python scripts/smoke_test.py --url URL [--model M] [--limit S]` | Endpoint base URL | One warm-up request (time printed, not gated) then one timed request. Prints PASS or FAIL. Exit 0 pass, 1 fail | Works on main. The owner confirmed a smoke run was done (Day 10); output not recorded here |
| `Makefile` | `make install / lint / format / test / check / deploy / smoke` | `ATLAS_URL` for `smoke` | | Works |

---

## 5. Data files

| File | What | Produced by | Tracked |
|---|---|---|---|
| `data/raw/treasury/sdn_enhanced.xml` | OFAC enhanced XML, 2026-10-15 | Downloaded by hand | Git LFS (`git lfs pull`) |
| `data/raw/treasury/sdn.csv`, `alt.csv`, `sdn_comments.csv` | Legacy OFAC CSVs | Downloaded by hand | Git, not read by code (cross-check only) |
| `data/splits/split_v1.csv` | 17,556 rows: `id`, `split` (12,289 train / 2,634 dev / 2,633 test) | `make_split.py --seed 0` | Git |

The split file is unchanged by Day 11 (the split logic did not change). Hashes of the current files are in `data/README.md`.

---

## 6. Tests (`tests/`, 38 pass)

| File | Covers |
|---|---|
| `test_perturb.py` (26 tests) | `is_latin`; `exact`; `transliteration` (only the primary name's own translation; mixed-script skipped); `native_alias` (alias outside the primary name; weak aliases excluded); `spelling_variant` (listed alias, rules, given-name rules on the First Name only, surnames never get the given-name rule, capital letters kept, legal-form swaps never change only punctuation, `Moh`/`Muh` rule only before `am`); legal-form swaps (equivalence, never mixes entity types, keeps case and commas); `alias` (a respelling is not an alias); `typo` (1-2 edits, never the name, skips short and non-Latin); `partial` (middle/patronymic drop, reorder, org legal-form drop); `common_name_fp` (keeps the given name, collision check); `load_seeds` on a small synthetic XML |
| `test_smoke.py` (6 tests) | `evaluate` pass, slow, HTTP error, empty text; `query` parses a fake response and handles a 503 |
| `test_split.py` (6 tests) | Same seed gives the same split and other seeds differ; input order does not matter; shared names and aliases stay in one split; chains form one cluster; case and punctuation match; 70/15/15 within 2 points on 4,000 synthetic entities |

Tests use synthetic data, so they run without Git LFS. Coverage of `src/atlas` is about 97%. `modal_app.py` is excluded in `pyproject.toml`.

CI (`.github/workflows/ci.yml`): `pip install -e ".[dev]"`, `ruff check .`, `ruff format --check .`, `pytest`.

---

## 7. Known defects and gaps

**Fixed on Day 11** (counts on train entities, from [week2/DAY10_DEFECT_REVIEW.md](week2/DAY10_DEFECT_REVIEW.md)):

- No-op legal-form swaps: 470 → 0.
- Lowercased first token from a rule: 29 → 0.
- `a\b` → `ah` on surnames (CASANOVA): now given-name only.
- Mixed-script "transliteration" aliases: skipped (175 still in the list).
- `oh`/`uh` rules fired on any token (`John` → `Juhn`, `Mohan` → `Muhan`): now `^moh`/`^muh` before `am` only.

**Still open:**

1. ~~Non-Latin aliases of a different name used as transliteration~~ fixed in Day 12 (D-013): `transliteration` uses only the primary name's own translation (437 seeds, 9.3%, had only wrong-alias candidates before). Still true: for organizations that translation is often a translation of meaning, not letter-for-letter; report persons and organizations apart.
2. `alias` and `spelling_variant` split listed aliases by a similarity cutoff (0.9). An organization alias that differs only by a legal form (`Ltd` vs `Limited`) can land in either one. It is a known leak, to check in the gold-slice review.
3. `common_name_fp` gives person queries only (organization generic-word queries are not written yet).
4. `typo` uses row neighbours only (no staggered rows) and Latin names only.

**Known shortcuts in the code** (marked `shortcut:` in the source): transliteration uses only aliases the list already has; given-name rules come from name parts, so a name with no First Name part falls back to its first token (wrong for Chinese and Korean order); legal-form groups are hand-picked.

**Serving gaps (fixed on `main` in `8416dcf`, ported from `claude/relaxed-cerf-gryqk8`):**
- `smoke.query` now follows redirects (Modal returns 303 for requests over 150 s, cold start).
- `modal_app.py` pins `transformers>=4.51.1,<5` (`vllm 0.8.5` crashes on transformers 5). Still unverified on a real deploy.
- `smoke.check_url` and `smoke_test.py` flag a Modal dashboard URL pasted by mistake.

Not ported from that branch: the Makefile `PYTHON` variable and the old Gate 1 docs and data files.

---

## 8. What it can and cannot do

**Can do today**
- Load all 17,556 Person and Organization seeds from the OFAC XML, with aliases, weak aliases and name parts.
- Generate `exact`, `transliteration`, `spelling_variant`, `alias`, `native_alias`, `typo` and `partial` query names, and `common_name_fp` queries with collision flags, for the seeds that qualify, deterministically for a given seed.
- Split the seeds into train, dev and test by entity, reproducibly, and check that the split holds.
- Audit the seed list and report counts.
- Query an OpenAI-compatible endpoint, time it, and pass or fail it against 2 s.

**Cannot do yet**
- Build eval pairs (query, list entry, label) with the collision flag stored, or the recall sets (700 pairs each for dev and test) or the negatives panels (3,000 names each). That is Day 12.
- Run any attacker strategy (0 of 12).
- Compute metrics: recall at fixed FPR, cluster bootstrap CIs, precision at prevalence (the stats module is Week 2 Day 13).
- Run a baseline (Jaro-Winkler, fine-tuned encoder, 1.5B zero-shot, frontier API).
- Train or run any model. The only model call in the repo is the Qwen smoke test.
- Make a screening decision, or serve the three-layer system.
- Produce a datasheet or a dataset release.

---

## 9. Unit of record for changes

Each change should leave four things current: the module row in section 3, the flowchart in section 2 if the logic changed, the test count in section 6, and the "Last verified" line at the top.

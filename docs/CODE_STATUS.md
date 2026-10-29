# Atlas: current code status

What the code on this branch does today, what it can do, and what it cannot yet do. It describes the code, not the plan (for the plan see [PROJECT_PLAN.md](PROJECT_PLAN.md)).

**Last verified:** Day 21 working tree on branch `claude/serene-wright-hj8g4y` (2026-10-27). `ruff check`, `ruff format --check` and `pytest` pass; `make verify` rebuilds the deterministic dev files and matches the committed ones. Step-by-step recipe: [REPRODUCE.md](REPRODUCE.md).

**Keep this file current:** when a function, script, input or output changes, update its row and its flowchart here in the same commit.

---

## 1. What the system does today

It reads the US Treasury OFAC enhanced SDN XML, turns each listed Person or Organization into a seed record, and can generate seven kinds of perturbed query names (plus `common_name_fp`) from each seed. It splits the seeds into train, dev and test by entity, and can send a prompt to a vLLM endpoint on Modal and check its latency.

It builds the full-size dev recall set (700 pairs), attacked set (12 attacks, 6,897 rows) and negatives panel (3,000), and the test set (built once, not scored). It scores five baselines on dev (Jaro-Winkler and token-set, a fine-tuned MiniLM encoder, the Qwen3.5-2B zero-shot judge, the OpenAI `gpt-6-luna` judge), each raw and normalized, reports recall at 1% FPR with cluster-bootstrap intervals, audits the negatives panel (D-023), runs the power check and the Gate 2 paired comparison (outcome Case B, D-024). It does **not** score the test set, train the Week 4 hardened encoder, or serve a screening decision.

```mermaid
flowchart LR
    XML[("OFAC enhanced XML<br/>Git LFS, 110 MB")] --> LS["load_seeds()<br/>seeds.py"]
    LS --> SEEDS[/"17,556 seed dicts<br/>sorted by id"/]
    SEEDS --> SPLIT["clusters() + assign_splits()<br/>split.py"]
    SPLIT --> CSV[("data/splits/split_v1.csv<br/>id, split")]
    SEEDS --> GEN["CATEGORIES[name](seed, rng)<br/>and make_common_name_fp(seeds)<br/>perturb.py"]
    GEN --> OUT[/"(query, detail) or None"/]
    OUT --> PAIRS["build_recall + build_panel<br/>pairs.py"]
    PAIRS --> PCSV[("data/pairs/*.csv<br/>+ manifest")]
    PCSV --> BASE["jaro_winkler_scores<br/>baselines.py"]
    BASE --> STATS["recall_at_fpr, bootstrap<br/>stats.py, power.py"]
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

### 2.9 Pair builder (`pairs.build_recall`, `pairs.build_panel`)

```mermaid
flowchart TD
    A["dev seeds + index = name_index(all seeds)"] --> R["build_recall(n)"]
    A --> P["build_panel(n)"]
    R --> R1["per category (7): collect seeds that qualify,<br/>shuffle with rng_for(seed, category, 'pairs')"]
    R1 --> R2["take n // 7 each (first categories get the remainder)"]
    R2 --> R3["collisions(index, query, seed_id) -> flag + ids"]
    R3 --> RO[("recall CSV: label 1")]
    P --> P1["counts by share: surname_hard 15%, given_hard 10%,<br/>org_form_hard 15%, control_person 30%, control_org 30%"]
    P1 --> P2["draw a name with rng_for(seed, kind|i, 'panel'), up to 20 tries"]
    P2 --> P3{"repeat, or the target's own name?"}
    P3 -- yes --> P2
    P3 -- no --> P4{"control and matches a listed name?"}
    P4 -- yes --> P2
    P4 -- no --> PO[("panel CSV: hard negatives may carry a collision flag")]
```

### 2.10 Power check (`power.minimum_detectable_effect`)

```mermaid
flowchart TD
    A["pilot scores: dev prototype, Jaro-Winkler"] --> B["disagreement with a second matcher (Levenshtein)<br/>at 1% FPR = share of positives where exactly one flags"]
    B --> C["for a gain of d points, per simulated study:"]
    C --> D["draw 700 positives and 3,000 negatives with replacement"]
    D --> E["flip pairs at random: misses become hits, hits become misses<br/>net gain d, total disagreement as measured"]
    E --> F["paired cluster bootstrap of recall(B) - recall(A)"]
    F --> G{"lower end of the 95% interval above 0?"}
    G --> H["power = share of studies where yes"]
    H --> I["bisection on d: smallest whole point with power >= 80%"]
```

### 2.11 Scripts and what they read and write

```mermaid
flowchart LR
    XML[("sdn_enhanced.xml")] --> PC["perturb_coverage.py<br/>prints counts + examples"]
    XML --> MS["make_split.py"]
    XML --> SA["seed_audit.py<br/>read-only report"]
    XML --> NC["native_script_check.py<br/>needs the analysis extra"]
    XML --> MP["make_pairs.py<br/>(make pairs)"]
    CSV --> MP
    MP --> PCSV[("data/pairs/dev_proto_*")]
    PCSV --> PW["power_check.py"]
    XML --> PW
    PW --> PJ[("dev_proto_power.json")]
    MS --> CSV[("split_v1.csv")]
    CSV --> SA
    URL[("endpoint URL")] --> ST["smoke_test.py"]
```

### 2.12 Attacks and the defence

```mermaid
flowchart LR
    R[("<tag>_recall.csv<br/>700 clean positives")] --> M["make_attacked.py"]
    M --> A["for each pair, each of the 12 attacks:<br/>attack(query, rng_for(seed, pair|attack))"]
    A --> N{"applies and changes the text?"}
    N -- yes --> O[("<tag>_attacked.csv<br/>one row per (pair, attack)")]
    N -- no --> S["skipped"]
    O --> SC["a system scores the attacked query"]
    SC -. "ablation: normalize() first" .-> SC2["NFKC, zero-width strip,<br/>confusable fold"]
    P[("clean negatives panel")] --> T["threshold at 1% FPR"]
    T --> SC
```

### 2.13 Baselines, the encoder, and the report

```mermaid
flowchart TD
    TR[("train entities")] --> MT["make_train_pairs.py"]
    MT --> TRI[("encoder_triplets.csv<br/>36,851, no held-out attacks")]
    TRI --> TE["train_encoder.py<br/>(owner's Mac)"]
    TE --> W[("encoder weights<br/>git-ignored, shared via Hugging Face")]
    D[("dev recall, attacked, panel")] --> SS["score_systems.py"]
    W --> SS
    SS --> SC[("data/results/dev_scores_SYSTEM.csv<br/>id, kind, score")]
    SC --> RB["report_baselines.py:<br/>threshold on clean negatives,<br/>recall + bootstrap CI, per attack,<br/>ties, normalize on/off"]
    SC --> PC["power_check.py --systems A,B"]
    RB --> J[("dev_baselines.json + tables")]
```

---

## 3. Library modules (`src/atlas/`)

### `config.py`: local environment settings

Loads the repo-root `.env` (if present) and exposes the OpenAI key and configurable API base URL and chat-completions endpoint. `.env.example` is the blank template; the real `.env` is git-ignored.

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

### `pairs.py`: recall set and negatives panel (D-007, D-014)

| Function | Inputs | Outputs | Notes |
|---|---|---|---|
| `build_recall(seeds, index, seed, n)` | one split's seeds, `name_index` of the whole list, int, int | list of dict rows (`pair_id, category, seed_id, schema, query, list_name, label=1, detail, collision, collision_ids`) | `n // 7` pairs per category of `perturb.CATEGORIES`; the first categories get the remainder. Shuffle is seeded per category. One pair per query string across categories (a repeat takes the next candidate). Fewer rows if a category has too few qualifying seeds. |
| `build_panel(seeds, index, seed, n, avoid=())` | same | list of dict rows (`name_id, kind, schema, query, target_id, detail, collision, collision_ids`) | Kinds and shares: `surname_hard` 15%, `given_hard` 10%, `org_form_hard` 15%, `control_person` 30%, `control_org` 30%. Controls come from the split's own tokens and are never listed names; hard negatives may collide (flagged). Up to 20 redraws per name. |
| `build_weak(seeds, index, seed, n)` | same | rows like the recall set, `category=weak_alias` | the 'confirm-only' set (D-007): one weak alias (OFAC `isLowQuality`) per entity as the query, label 1 |
| `edge_counts(rows)`, `near_duplicates(rows, cutoff=0.97)` | rows | counts | single-token / under 5 characters / 8+ tokens; pairs of different entities with near-identical queries (Jaro-Winkler) |

### `stats.py`: evaluation statistics (pure Python)

| Function | Inputs | Outputs | Notes |
|---|---|---|---|
| `threshold_at_fpr(neg, fpr)` | negative scores | score a name must exceed | at most `fpr` of the negatives are above it |
| `recall_at_fpr_ties(pos, neg, fpr)` | scores | `(strict, randomized)` recall | they differ only when scores tie at the threshold (D-015 watch item 1); the report shows both |
| `recall_at_fpr(pos, neg, fpr=0.01)` | positive and negative scores | float | strictly greater than the threshold; ties are not flagged |
| `precision_at_prevalence(tpr, fpr, prevalence)`, `alerts_per_10k(...)` | rates | float | precision = TPR*pi / (TPR*pi + FPR*(1-pi)) |
| `bootstrap_recall(pos, pos_ids, neg, neg_ids, fpr, n_boot, seed)` | scores and cluster ids | list of replicates | whole clusters resampled; positives and negatives separately |
| `bootstrap_diff(pos_a, pos_b, pos_ids, neg_a, neg_b, neg_ids, ...)` | two systems on the same pairs | replicates of recall(A) - recall(B) | paired: same resampled clusters for both |
| `ci(values, level=0.95)` | replicates | (low, high) | percentile interval |
| `percentile(samples, q)`, `latency_ci(samples, q=0.99, ...)` | latencies | value; (point, low, high) | nearest-rank percentile; requests resampled one by one |

### `baselines.py`: baseline 0 (Jaro-Winkler screening)

| Function | Inputs | Outputs | Notes |
|---|---|---|---|
| `screening_list(seeds, include_aliases=True, preprocess=None)` | seeds | sorted, de-duplicated `norm_key` of every primary name plus strong aliases and native-script names (42,719 strings) | weak aliases are left out (D-007). `include_aliases=False` gives the 17,536 primary names of D-014: a labelled ablation, not the baseline (D-015) |
| `jaro_winkler_scores(queries, names)` | strings | best Jaro-Winkler similarity (0-1) per query | `rapidfuzz`; 1,200 queries over 42,719 strings take a few seconds |
| `levenshtein_scores(queries, names)` | strings | best normalized Levenshtein similarity | not a Gate 2 baseline; a second matcher for the power check |
| `token_set_scores(queries, names)` | strings | best token-set similarity (0-1) | ignores word order; 1.0 whenever one name's words are a subset of the other's, so it ties heavily at the top: on the dev panel 186 of 2,997 negatives score exactly 1.0, and it cannot reach 1% FPR |
| `listed_strings(seeds, preprocess=None)` | seeds | the screening list as written (not lowercased), for models that read text as is | used by the encoder |

The judge baselines (`src/atlas/judge.py`, `make_candidates.py`, `score_judge.py`) are written for the Qwen3.5-2B zero-shot model; the frontier API client is not written yet (Day 20). The encoder code is written but the model is trained on the owner's Mac (`docs/TRAIN_ENCODER.md`).

### `power.py`: power check for the Gate 2 primary comparison (D-008)

| Function | Inputs | Outputs | Notes |
|---|---|---|---|
| `simulate_power(pos, neg, delta, discordant, n_pos, n_neg, ...)` | pilot scores, gain, share of disagreement, planned sizes | power in [0, 1] | draws a study of the planned size from the pilot, flips pairs at random to make system B, runs the paired bootstrap, counts studies whose 95% interval is above 0 |
| `minimum_detectable_effect(pos, neg, discordant, n_pos, n_neg, target=0.8, max_points=30, ...)` | same | (smallest whole-point gain, powers tried) | bisection; `None` if `max_points` is not enough |

### `attacks.py`: the 12 attacker strategies and the defence (D-007, D-016)

Contract: `attack(text, rng) -> (attacked, detail) | None`. Registry `ATTACKS` (in plan order), `HELD_OUT = (homoglyph, phonetic, flooding)`.

| Attack | What it does | Applies to (dev, of 700) |
|---|---|---|
| `homoglyph` | 1-3 Latin letters become Cyrillic or Greek lookalikes (48-entry table) | 500 |
| `zero_width` | 1-3 invisible characters inside the name | 700 |
| `unicode_norm` | fullwidth or math-bold letters, or decomposed accents | 583 |
| `translit_collapse` | strip diacritics, collapse sh/ch/kh/zh/ts, or drop a long word's inner vowels | 564 |
| `reorder` | swap first and last, move last to front, or "Last, rest" | 669 |
| `middle_truncation` | drop middle tokens or shorten them to initials | 518 |
| `affix_strip` | remove a particle, honorific, generational suffix or legal form | 209 |
| `phonetic` | 1-3 sound-alike substitutions | 474 |
| `abbreviation` | shorten words (case kept) or the first name to an initial | 611 |
| `legal_suffix` | add a legal-entity word | 700 |
| `flooding` | add 2-4 very common name words at the front or back | 700 |
| `inversion` | reverse the whole name ("Bank of Alpha" to "Alpha Bank") | 669 |

`normalize(text)` is the defence: NFKC, zero-width strip, confusable fold (only inside tokens that mix Latin with Cyrillic or Greek; a ZWNJ between Arabic letters is kept). It undoes zero_width, unicode_norm and homoglyph (tested) and nothing else.

### `encoder.py`: baseline 1, the bi-encoder (imports `torch` lazily; extra `encoder`)

| Function | Inputs | Outputs | Notes |
|---|---|---|---|
| `load(path, device=None)` | model directory or Hugging Face id | `(tokenizer, model, device)` | converts fp16 weights to float32; `pick_device()` prefers mps, then cuda, then cpu |
| `embed_batch`, `encode(tok, model, texts, device, batch=256, max_len=48)` | texts | L2-normalized mean-pooled embeddings (CPU float32, input order) | the same pooling as the base model |
| `best_cosine(query_vecs, list_vecs)`, `encoder_scores(queries, list_texts, tok, model, device)` | | best cosine of each query to any listed string | the encoder's score |
| `train(rows, tok, model, device, epochs, batch, lr, seed, max_len, scale=20)` | triplet dict rows | loss per step | contrastive loss over in-batch positives and hard negatives; a candidate whose text equals the anchor's positive is masked |

### `trainpairs.py`: encoder training triplets (D-009, D-016)

`build_triplets(train_seeds, index, seed, clean_per_seed=2, attacked_per_seed=1)` gives rows `(anchor, positive, negative, entity_id, source)`: perturbed queries and queries attacked by the nine non-held-out attacks; positive = the primary name; hard negative = the most similar primary name (Jaro-Winkler) of a different name cluster. Train entities only.

### `gold.py`: the 50-pair gold slice (D-007)

| Function | Inputs | Outputs | Notes |
|---|---|---|---|
| `build_gold(recall, panel, list_name_of, seed, per_category=5, per_kind=3)` | the test CSV rows, a function giving a negative's list name | `(blank rows, key rows)` | stratified, collisions left out, shuffled; blank rows carry only `gold_id, query, list_name, owner_label, owner_note`; the key (category, generator label) is rebuilt from the same seed, never stored with the slice |
| `LABELS` | | `{"same": 1, "different": 0}` | anything else (`unsure`, blank) is left out of agreement |

`stats.wilson(k, n)` gives the 95% interval used for the agreement.

### `evalio.py`: shared readers for the eval scripts (Day 21 cleanup)

| Function | Inputs | Outputs | Notes |
|---|---|---|---|
| `read_rows(path)` | CSV path | list of dicts | Used by `report_baselines`, `gate2_compare`, `power_check`, `fpr_table`, `audit_estimate`. |
| `load_scores(results_dir, tag, system)` | | `{id: score}` | Reads `<tag>_scores_<system>.csv`. |
| `dropped_negatives(labels_path, drop)` | audit labels CSV; `drop` in `none`, `high`, `all` | set of `name_id` | `high` = `same_entity=yes` with confidence `high` or `owner` (the gate input, D-023 item 7); `all` adds `low`; `none` is the original panel. One definition for every script. |

### `api_judge.py`: baseline 3, the OpenAI API judge (D-018, D-022)

The request URL is assembled from `OPENAI_API_BASE_URL` and `OPENAI_API_CHAT_COMPLETIONS_ENDPOINT` in `config.py`.

| Function | Inputs | Outputs | Notes |
|---|---|---|---|
| `api_votes(client, model, query, listed, k)` | async httpx client, names | dict: `answers`, `yes`, `unparseable`, `served_model`, token counts | One request with the frozen `atlas.judge.messages`, `n=k` samples at the default temperature, `reasoning_effort: none`, `max_completion_tokens: 32`. The pair score is `yes / k`. Retries 429, 5xx and dropped connections with backoff (5 attempts); other errors raise. |
| `is_yes(text)`, `is_parseable(text)` | one sample | bool | Case and trailing `.!` ignored. An unparseable sample counts as No and is reported. |
| `cost_usd(prompt, completion)` | token counts | float | Third-party list price, confirmed by the owner; not checked against openai.com (the proxy blocks it). |

### `scripts/score_api_judge.py` (Day 20-21)

Run: put `OPENAI_API_KEY` in the repo-root `.env`, then `python scripts/score_api_judge.py [--tag dev] [--k 5] [--normalize] [--limit N] [--concurrency 16] [--max-cost 20] [--fresh]`.
Reads the encoder shortlist `data/results/<tag>_candidates.csv`. Resumable (finished pairs are skipped on rerun). Writes `data/results/<tag>_judge_gpt6_luna[_norm]_pairs.csv` (per pair: `yes`, `k`, `unparseable`, `answers`), `_cost.json`, and `<tag>_scores_gpt6_luna[_norm].csv` (best pair vote share per query). The normalized run reuses the raw votes for queries `normalize` leaves unchanged. `scripts/judge_sanity.py` runs the identical, unrelated and role-swap controls. Records: `docs/week3/DAY20_BASELINES.md`, `docs/week3/DAY21_GATE2.md`.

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
| `make_pairs.py` | `make pairs` or `python scripts/make_pairs.py [--split dev\|test] [--seed 0] [--recall 200] [--panel 1000] [--weak 100] [--tag dev_proto]` | XML, split file | `data/pairs/<tag>_recall.csv`, `_panel.csv`, `_weak.csv`, `_ambiguous.csv`, `_manifest.json` (seed, counts, collisions, edge cases, near-duplicates, SHA-256 of XML, split, code and outputs). Stops if a query repeats or a panel name equals a recall query. Refuses to overwrite a test set (built once). Rerun is byte-identical | Works. Full size: `--recall 700 --panel 3000 --tag dev` and `--split test --tag test` (both built) |
| `score_systems.py` | `python scripts/score_systems.py [--tag dev] [--systems jw,jw_norm,tokenset,tokenset_norm] [--encoder PATH]` | the recall, attacked and panel CSVs; XML | one `data/results/<tag>_scores_<system>.csv` per system (id, kind, score) for clean, attacked and negative queries. `_norm` systems run `normalize` first. About 1 minute per Jaro-Winkler or Levenshtein system, 6 for token-set | Works (dev: jw, jw_norm, tokenset, tokenset_norm, lev_norm) |
| `report_baselines.py` | `python scripts/report_baselines.py [--tag dev] [--boot 2000] [--panel-labels FILE --drop high\|all]` | the pair CSVs and score files | markdown tables (overall with CIs, per attack, per category, tie check, normalize on/off paired) and `data/results/<tag>_baselines.json`. About 5 minutes | Works. Includes the OpenAI judge (`gpt6_luna`, vote share, D-022); at 1% FPR its strict recall is 0 (it answers Yes to 404 of 3,000 negatives with 5 of 5 votes); see `docs/week3/DAY20_BASELINES.md` |
| `make_train_pairs.py` | `python scripts/make_train_pairs.py [--mine-from DIR] [--weak-boost 3] [--stack 0.3] [--name N]` (defaults rebuild v1; D-027 arms A1, A2) | XML, split file | `data/train/encoder_triplets.csv` (36,851 rows) and its manifest. Byte-identical on rerun | Works (built, committed) |
| `train_encoder.py` | `python scripts/train_encoder.py [--half] [--out models/encoder_v1]` | the triplets; base model from Hugging Face | model + tokenizer + `train_log.json`. Run on a laptop; see `docs/TRAIN_ENCODER.md` | Written and tested on a tiny model; **not yet run on the real model** |
| `power_check.py` | `python scripts/power_check.py [--n-pos 700] [--n-neg 3000] [--primary-only] [--systems A,B] [--panel-labels FILE]` | the dev prototype files, XML | Prints and writes `data/pairs/dev_proto_power.json`: baseline recall, measured disagreement, smallest detectable gain at three disagreement levels. About 10 minutes | Works |
| `make_attacked.py` | `python scripts/make_attacked.py [--tag dev]` | `data/pairs/<tag>_recall.csv` | `<tag>_attacked.csv` (one row per applicable pair and attack: 6,897 for dev) and `<tag>_attacked_manifest.json` (per-attack coverage, SHA-256 of input, attack code, output). The panel is not attacked. The attacked test set is built once. Rerun is byte-identical | Works (dev built) |
| `make_gold.py` | `python scripts/make_gold.py` | the built test set, XML | `data/gold/gold_slice.csv` with blank labels; refuses to overwrite | Works. Waiting for the owner's labels (`data/gold/LABELING.md`) |
| `gold_report.py` | `python scripts/gold_report.py` | the labelled slice, the test set | per-group agreement with the generator with Wilson intervals, and every disagreement. Diagnostic only | Works (checked on a fake-labelled scratch copy); needs real labels |
| `native_script_check.py` | `python scripts/native_script_check.py` (needs `pip install -e ".[analysis]"`) | XML (default path) | A table: how closely romanized Cyrillic matches the Latin name, for the primary name's own translation vs other strong aliases, split by Person and Organization | Works. Deterministic. Numbers in `docs/week2/NATIVE_SCRIPT_ANALYSIS.md` |
| `smoke_test.py` | `python scripts/smoke_test.py --url URL [--model M] [--limit S]` | Endpoint base URL | One warm-up request (time printed, not gated) then one timed request. Prints PASS or FAIL. Exit 0 pass, 1 fail | Works on main. The owner confirmed a smoke run was done (Day 10); output not recorded here |
| `make_candidates.py` | `python scripts/make_candidates.py --encoder models/encoder_v1 [--k 5]` | pair files, XML, trained encoder | `data/results/<tag>_candidates.csv`: the encoder's k best listed strings per query (id, kind, rank, candidate, cosine); queries normalized and lowercased | Written Day 20; needs the weights (Mac); not yet run |
| `score_judge.py` | `python scripts/score_judge.py [--model Qwen/Qwen3.5-2B] [--normalize] [--limit N]` | candidates file, pair files | `<tag>_judge_<name>_pairs.csv` (resumable) and `<tag>_scores_<name>.csv` (best pair score per query = logit Yes - logit No, thinking off); sanity-checks the model first | Written Day 20; mechanics checked on a tiny random Qwen3.5 model; real weights not run |
| `modal_judge.py` | `modal run scripts/modal_judge.py [--tag dev\|test] [--normalize] [--batch 16] [--limit N]` | `<tag>_candidates.csv`, pair files | Runs tagged `score_judge.py` on a Modal GPU and writes tagged pair/score files to `data/results/`; progress saved on a Modal volume (resumable) | Test-tag support prepared; not run |
| `score_api_judge.py` | `python scripts/score_api_judge.py [--normalize]` | candidates file, pair files, `OPENAI_API_KEY` from `.env` | pairs, cost and scores files for `gpt6_luna[_norm]` (vote share of k = 5) | Works, run on dev (D-022) |
| `judge_sanity.py` | `python scripts/judge_sanity.py` | candidates, recall pairs, `OPENAI_API_KEY` from `.env` | `data/results/dev_judge_sanity.csv` and a printed summary of the identical / unrelated / swap controls | Works, run on dev |
| `make_audit_sample.py` | `python scripts/make_audit_sample.py --n 200 --prefix B --exclude-key K --key-out K2` | panel, `gpt6_luna` scores, candidates | blind sheet `data/audit/dev_audit<N>_blind.csv` and a key | Works (D-023) |
| `make_pool_review.py` | `python scripts/make_pool_review.py [--tag TAG] [--systems S ...] --labelled-key K [K ...] --key-out POOL_KEY` | tagged panel, candidates and system score files; labelled keys | blind review sheet `data/audit/<tag>_pool_review_blind.csv` and a key; defaults include the three D-028 seeds and `gpt6_luna` (D-029) | Dev mode works; test mode prepared for the post-score audit (D-023 item 6) |
| `audit_estimate.py` | `python scripts/audit_estimate.py` | audit labels and keys, panel, `gpt6_luna` scores | prints the stratified estimate of real matches among the negatives (about 235, 7.8%) | Works |
| `fpr_table.py` | `python scripts/fpr_table.py --panel-labels data/audit/dev_panel_labels.csv` | pair files, score files, labels | markdown table: attacked recall at 1-20% FPR (`>=` operating points) | Works |
| `gate2_compare.py` | `python scripts/gate2_compare.py --panel-labels data/audit/dev_panel_labels.csv --mde 7` | pair files, score files, labels | `data/results/dev_gate2_compare.json`: best judge vs better baseline on three panels, Case A / B / gray (D-008, D-024) | Works; result Case B |
| `compare_arms.py` | `python scripts/compare_arms.py --baseline encoder_norm --arms A,B --panel-labels data/audit/dev_panel_labels.csv` | pair files, score files, labels | attacked recall, paired gain, clean change and per-attack table per hardening arm; applies the D-027 selection rule; `dev_hardening_compare.json` | Works (D-027) |
| `Makefile` | `make install / lint / format / test / check / deploy / smoke / pairs / verify / report / gate2 / tables` | `ATLAS_URL` for `smoke` | | Works |

---

## 5. Data files

| File | What | Produced by | Tracked |
|---|---|---|---|
| `data/raw/treasury/sdn_enhanced.xml` | OFAC enhanced XML, 2026-10-15 | Downloaded by hand | Git LFS (`git lfs pull`) |
| `data/raw/treasury/sdn.csv`, `alt.csv`, `sdn_comments.csv` | Legacy OFAC CSVs | Downloaded by hand | Git, not read by code (cross-check only) |
| `data/splits/split_v1.csv` | 17,556 rows: `id`, `split` (12,289 train / 2,634 dev / 2,633 test) | `make_split.py --seed 0` | Git |
| `data/pairs/dev_proto_recall.csv` | 200 dev recall pairs (28-29 per category), 1 collision | `make pairs` | Git |
| `data/pairs/dev_proto_panel.csv` | 1,000 dev negatives panel names, 1 collision | `make pairs` | Git |
| `data/pairs/dev_proto_weak.csv`, `dev_proto_ambiguous.csv` | 100 weak-alias pairs; the colliding rows | `make pairs` | Git |
| `data/train/encoder_triplets.csv`, manifest | 36,851 training triplets from train entities | `make_train_pairs.py` | Git |
| `data/results/dev_scores_*.csv`, `dev_baselines.json` | per-system scores and the baseline metrics on dev | `score_systems.py`, `report_baselines.py` | Git |
| `data/pairs/dev_attacked.csv`, `dev_attacked_manifest.json` | the dev recall set under the 12 attacks, 6,897 rows | `make_attacked.py` | Git |
| `data/pairs/dev_*.csv`, `test_*.csv`, `*_manifest.json` | full-size dev and test: 700 recall pairs, 3,000 panel names, 100 weak pairs, ambiguous rows | `make_pairs.py --split dev\|test` | Git |
| `data/pairs/dev_proto_manifest.json` | seed, counts, SHA-256 of XML, split, code and outputs | `make pairs` | Git |
| `data/pairs/dev_proto_power.json` | power-check inputs and results | `power_check.py` | Git |
| `data/pairs/dev_{recall,panel,weak,ambiguous}.csv` | full-size dev set | `make_pairs.py --split dev` | Git |
| `data/results/dev_candidates.csv` | encoder top-5 shortlist per dev query (both judges read it) | `make_candidates.py` | Git |
| `data/results/dev_judge_*_pairs.csv`, `dev_scores_{qwen35_2b,gpt6_luna}[_norm].csv`, `dev_judge_gpt6_luna*_cost.json`, `dev_judge_sanity.csv` | judge answers per pair, scores per query, API cost, controls | `modal_judge.py`, `score_api_judge.py`, `judge_sanity.py` | Git |
| `data/results/dev_baselines{,_corrected_high,_corrected_all}.json` | metrics on the original, gate and all-flagged-removed panels | `report_baselines.py` | Git |
| `data/results/dev_gate2_compare.json` | Gate 2 paired comparison (Case B) | `gate2_compare.py` | Git |
| `data/pairs/dev_power_*_corrected_high.json` | power check with Qwen and with gpt6_luna on the gate panel | `power_check.py` | Git |
| `data/audit/` | blind sheets, keys, labels for the panel audit; `dev_panel_labels.csv` is the merged label file (553 rows) | `make_audit_sample.py`, `make_pool_review.py`, labelling | Git |

The split file is unchanged since Day 10. Hashes of the current files are in `data/README.md` and the manifest.

---

## 6. Tests (`tests/`, 119 tests in 15 files (117 run without torch); the 5 encoder tests are skipped where `torch` is not installed, e.g. CI)

| File | Covers |
|---|---|
| `test_perturb.py` (25 tests) | `is_latin`; `exact`; `transliteration` (only the primary name's own translation; mixed-script skipped); `native_alias` (alias outside the primary name; weak aliases excluded); `spelling_variant` (listed alias, rules, given-name rules on the First Name only, surnames never get the given-name rule, capital letters kept, legal-form swaps never change only punctuation, `Moh`/`Muh` rule only before `am`); legal-form swaps (equivalence, never mixes entity types, keeps case and commas); `alias` (a respelling is not an alias); `typo` (1-2 edits, never the name, skips short and non-Latin); `partial` (middle/patronymic drop, reorder, org legal-form drop); `common_name_fp` (keeps the given name, collision check); `load_seeds` on a small synthetic XML |
| `test_smoke.py` (7 tests) | `evaluate` pass, slow, HTTP error, empty text; `query` parses a fake response and handles a 503; `check_url` flags the Modal dashboard URL |
| `test_split.py` (6 tests) | Same seed gives the same split and other seeds differ; input order does not matter; shared names and aliases stay in one split; chains form one cluster; case and punctuation match; 70/15/15 within 2 points on 4,000 synthetic entities |
| `test_pairs.py` (12 tests) | equal quotas and remainder rule; only the given seeds; determinism and seed dependence; a query matching another listed entry is flagged; panel shares, unique names, controls never listed, hard negatives keep their surname or legal form and never equal their own target; one pair per query string; the panel never reuses a recall query; the weak set; edge counts and near-duplicates |
| `test_stats.py` (10 tests) | ties at the threshold: strict and randomized recall agree unless scores tie; | threshold and recall at FPR (strict, ties not flagged); precision and alerts at a prevalence; percentile interval; bootstrap reproducible and seed-dependent; clusters resampled whole; paired difference zero for identical systems and positive for a better one; latency percentile and CI |
| `test_baselines.py` (7 tests) | the preprocess option and the token-set scorer (a subset scores 1.0); | screening list has primary names and strong aliases but not weak ones; primary-only ablation list; a listed alias matches only when aliases are in the list; exact match scores 1; textbook Jaro-Winkler value (MARTHA / MARHTA, 0.9611); unrelated name scores low |
| `test_attacks.py` (21 tests) | 12 attacks and 3 held out; every attack changes its output, is deterministic and applies somewhere; `None` when there is nothing to attack; per-attack properties (homoglyph uses Cyrillic or Greek, zero-width adds only invisible characters, structure and word attacks, lossy transliteration, phonetic); `normalize` undoes zero_width, unicode_norm and homoglyph and leaves genuine Persian, Russian and mixed text alone |
| `test_gold.py` (4 tests) | gold slice stratified with collisions left out; blank rows hide category and label; deterministic and shuffled; Wilson interval |
| `test_encoder.py` (5 tests) | on a tiny random BERT, no downloads: embeddings unit length and independent of batch size; `best_cosine` equals brute force; training lowers the loss and pulls each perturbed name to its listed name; duplicate positives in a batch are masked; fp16 save and reload |
| `test_trainpairs.py` (4 tests) | v1 defaults deterministic; `weak_boost` raises the weak-attack share; `stack` makes two-attack anchors; `swap_negatives` picks the first candidate from another cluster |
| `test_evalio.py` (2 tests) | the three panels from the audit labels (`none`, `high`, `all`) and the score-file reader |
| `test_judge.py` (3 tests) | the frozen prompt carries both names and asks for one word; best pair score per query; top-k shortlist order |
| `test_api_judge.py` (6 tests) | Yes/No parsing; cost from per-million prices; request asks for k samples at the default temperature; unparseable samples counted as No; retry on 429; client errors raise |
| `test_power.py` (4 tests) | power rises with the gain and falls with disagreement; net gain stays the asked gain when hits are scarce; the minimum detectable effect is the first gain reaching 80% (about 10 s) |

Tests use synthetic data, so they run without Git LFS. Coverage of `src/atlas` is above the 80% target (see `pytest` output). `modal_app.py` is excluded in `pyproject.toml`.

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
5. **Token-set cannot operate at 1% FPR on the dev panel.** 6.2% of negatives (186 of 2,997) score exactly 1.0, because the panel's names are built from words of listed names and token-set scores any subset as a perfect match. Strict recall is 0%; with ties split at random it is 5.9% (8.6% normalized). It is reported, not used as a comparator.
6. ~~The encoder is not trained yet~~ trained and scored on dev (Day 19, D-016). It is the better baseline in Gate 2.
7. ~~The gold slice has no labels yet~~ labelled by the owner on Day 20: 43 of 50 agree with the generator ([week3/GOLD_REPORT.md](week3/GOLD_REPORT.md)).
8. **The dev negatives panel contains real matches** (about 235 of 2,997, D-023). The corrected panel (labels in `data/audit/dev_panel_labels.csv`) is the gate input; the labels are model drafts the owner accepted, not independent human labels. The test panel is audited only after the single scoring pass (D-023 item 6).
9. **`gpt6_luna` has six score levels**, so recall at 1% FPR is a resolution floor (0.0), not a measurement (D-024). The n = 20 revisit is open.
10. **Two threshold conventions.** `report_baselines.py` and `gate2_compare.py` use strict `>`; `fpr_table.py` uses `>=` and prints the actual FPR. See [REPRODUCE.md](REPRODUCE.md) section 3.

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
- Build a dev or test recall set, negatives panel, weak-alias set and ambiguous set with a manifest of hashes (`make pairs`, `make_pairs.py --split`), identical on rerun.
- Score queries with Jaro-Winkler against the whole list, compute recall at a fixed false-positive rate, precision at a prevalence, cluster-bootstrap and paired intervals, and latency intervals.
- Run the power check for the Gate 2 primary comparison.
- Query an OpenAI-compatible endpoint, time it, and pass or fail it against 2 s.
- Apply the 12 attacks and `normalize`; train and score the encoder; score the Qwen and OpenAI judges on the encoder shortlist (resumable, with cost caps); report recall at 1% FPR with cluster-bootstrap intervals on the original and corrected panels; run the power check and the Gate 2 paired comparison; and rebuild every deterministic dev file with `make verify`.

**Cannot do yet**
- Score the test set (built, hashed, deliberately not scored; D-007). Full-size dev and test sets exist in `data/pairs/`.
- Anything on the test set, anything Week 4 (tokenization study, encoder hardening), and the n = 20 API-judge revisit.
- Make a screening decision, or serve the three-layer system.
- Produce a finished datasheet (a draft exists, `docs/DATASHEET.md`) or a dataset release.

---

## 9. Unit of record for changes

Each change should leave four things current: the module row in section 3, the flowchart in section 2 if the logic changed, the test count in section 6, and the "Last verified" line at the top.

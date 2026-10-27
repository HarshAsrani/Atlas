# Datasheet: Atlas sanctions-name evaluation set (skeleton)

Status: **draft (Day 16)**. Facts below are true of the dev prototype (`data/pairs/dev_proto_*`); entries marked TODO are filled when the full dev and test sets exist (Week 3). Follows the usual datasheet headings. Not for compliance use.

## 1. Motivation
- **Purpose:** measure how well a name-matching system recognises a sanctioned name that has been changed (transliterated, respelled, mistyped, shortened, replaced by an alias), while not flagging innocent names. First use case of the Atlas detection project.
- **Who made it, who paid:** a single-person project; no external funding. TODO: name, contact, repository link.

## 2. Composition
- **Instances:** two kinds.
  - *Recall pairs* `(query, list_name, label=1)`: a perturbed form of a listed entity's primary name. Categories: exact, transliteration, spelling_variant, alias, native_alias, typo, partial (taxonomy v1.2).
  - *Negatives panel*: names that must not match, in five kinds: `surname_hard` (listed surname, other given name), `given_hard` (listed given name, other surname), `org_form_hard` (listed legal form, other words), `control_person`, `control_org` (random recombinations).
- **Size:** full-size dev and test, each 700 recall pairs (100 per category), 3,000 panel names (450 / 300 / 450 / 900 / 900 by kind), 100 weak-alias pairs and the colliding rows as a separate ambiguous set (dev: 1 recall, 3 panel, 3 weak collisions; test: 0, 1, 2). The test set is built and hashed but not scored. A 200-pair, 1,000-name dev prototype also exists (`dev_proto_*`). Edge cases (single-token, under 5 characters, 8+ tokens) are counted in each manifest.
- **Fields:** recall: `pair_id, category, seed_id, schema, query, list_name, label, detail, collision, collision_ids`. Panel: `name_id, kind, schema, query, target_id, detail, collision, collision_ids`.
- **Splits:** entity-level 70/15/15 (`data/splits/split_v1.csv`, 17,556 entities, 17,374 clusters; entities sharing a name or alias are never separated). Pairs are built per split; only dev exists so far. The test set is scored once.
- **Collisions:** a query that also equals a name or alias of another listed entry is kept, flagged `collision=true` with the ids, and held out of headline numbers (reported with and without).
- **What is not in it:** dates of birth, addresses, identifiers, vessels, aircraft. Only names, aliases and name parts.
- **Sensitive content:** the list names are real people and organizations that the US Treasury has sanctioned. Controls are synthetic recombinations, not real people; a recombined name can coincide with a real person by chance (checked only against the sanctions list).
- **Weak aliases** (OFAC `isLowQuality`: nicknames, noms-de-guerre) are excluded from the headline positives (D-007) and are TODO as a separate 'confirm-only' set.

## 3. Collection and generation
- **Source:** one source, the US Treasury OFAC enhanced SDN XML, data as of 2026-10-15, retrieved 2026-10-16 (D-006). Public domain as a US government reference publication; not legal advice. SHA-256 of the file is in `data/README.md` and every manifest.
- **Seeds:** `atlas.seeds.load_seeds` (Person and Organization entities; bidi-control characters stripped).
- **Queries:** programmatic, from `atlas.perturb` with a per-(seed, entity, category) random stream (`rng_for`), so any run is repeatable. No human labeling. A 50-pair gold slice (35 positives, 5 per category, and 15 negatives, 3 per panel kind), drawn from the test set and labelled by the owner alone, measures label noise; it is never used for tuning (D-007). It is labelled and reported in `docs/week3/GOLD_REPORT.md`.
- **Reproduce:** `make pairs` (full-size dev) and `make verify`; the full recipe is `docs/REPRODUCE.md`. The manifest records seed, counts, and SHA-256 of the XML, the split file, the code files and the outputs.

## 4. Preprocessing
Bidi controls removed; names matched case-, punctuation- and spacing-insensitively (`norm_key`); aliases de-duplicated case-insensitively; native-script translations kept in two roles (`native_names` for the primary name's own translation, otherwise `native_alias`, D-013).

## 5. Uses
- **Intended:** comparing name-matching systems under perturbation: recall at a fixed false-positive rate with cluster-bootstrap intervals, and per-category results (descriptive; a category claim needs at least 100 pairs).
- **Not suitable for:** real screening or compliance decisions; measuring performance on real customer names (controls are recombined from sanctions-list tokens, which may make the false-positive rate read higher or lower than on real customers).

## 6. Known limitations
- Baseline definition matters: systems screen against the primary names **plus strong aliases and native-script names** (D-015), as a real screening list does, so on clean queries alias, native_alias and transliteration are near-exact lookups (Jaro-Winkler 100% on the prototype). Against primary names alone the same baseline scores 0% on them and 35% overall instead of 79%; that is reported only as a labelled list-coverage ablation.
- Seven of the eight categories are strings OFAC itself filed or simple rewrites of them, so clean-query results say little about disguised names; attacked queries (Week 3) are the adversarial part. Until then, interim results say "perturbed forms of listed names".
- For organizations the primary-name translation is often a translation of meaning, not letter-for-letter (D-013): report persons and organizations apart. `native_alias` is about 80% Cyrillic.
- Perturbations are rule-based and hand-written; some produce names a real person would not write. Defect reviews: `docs/week2/DAY10_DEFECT_REVIEW.md`, `DAY11_REVIEW.md`. Organization alias vs spelling_variant can overlap for legal-form-only differences.
- **Panel negatives are not all negatives** (D-023): the panel is negative by construction, and an audit of the dev panel estimates about 7.8% of its non-collision negatives are near-spellings of listed names. The release carries the audit labels and a corrected-panel option; the labels are model drafts accepted by the owner, not independent human labels. The test panel is audited after the single scoring pass.
- Label noise: the 50-pair gold slice is labelled (43 of 50 agree with the generator, `docs/week3/GOLD_REPORT.md`); with 50 pairs the overall interval is about 19 points wide, so it is a sanity check, not validation.

## 7. Distribution and maintenance
- **License:** derived data from public-domain sources, to be released under a permissive licence; code licence undecided (D-012). TODO: choose, add the retrieval date and "not for compliance use" notice to every release file.
- **Versioning:** split `v1`; pairs are regenerated from (XML hash, split hash, seed, code hash). A new OFAC snapshot means a new split.
- **Maintenance:** TODO.

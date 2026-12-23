# Datasheet: Atlas sanctions-name evaluation set (draft)

Status: **draft (2026-11-14)**. The full dev and test sets exist. The original Gate 3 and separate supplemental challenger scores, audits, and reports are frozen. The [release package](week12/RELEASE_PACKAGE.md) proposes a distribution scope for owner review. Not for compliance use.

## 1. Motivation
- **Purpose:** measure how well a name-matching system recognises a sanctioned name that has been changed (transliterated, respelled, mistyped, shortened, replaced by an alias), while not flagging innocent names. First use case of the Atlas detection project.
- **Who made it, who paid:** GitHub user `HarshAsrani`'s single-person [Atlas project](https://github.com/HarshAsrani/Atlas); no external funding is recorded. Use repository issues for contact and corrections.

## 2. Composition
- **Instances:** two kinds.
  - *Recall pairs* `(query, list_name, label=1)`: a perturbed form of a listed entity's primary name. Categories: exact, transliteration, spelling_variant, alias, native_alias, typo, partial (taxonomy v1.2).
  - *Negatives panel*: names that must not match, in five kinds: `surname_hard` (listed surname, other given name), `given_hard` (listed given name, other surname), `org_form_hard` (listed legal form, other words), `control_person`, `control_org` (random recombinations).
- **Size:** full-size dev and test, each 700 recall pairs (100 per category), 3,000 panel names (450 / 300 / 450 / 900 / 900 by kind), 100 weak-alias pairs and the colliding rows as a separate ambiguous set (dev: 1 recall, 3 panel, 3 weak collisions; test: 0, 1, 2). The original Gate 3 systems were scored once on the test set. A 200-pair, 1,000-name dev prototype also exists (`dev_proto_*`). Edge cases (single-token, under 5 characters, 8+ tokens) are counted in each manifest.
- **Fields:** recall: `pair_id, category, seed_id, schema, query, list_name, label, detail, collision, collision_ids`. Panel: `name_id, kind, schema, query, target_id, detail, collision, collision_ids`.
- **Splits:** entity-level 70/15/15 (`data/splits/split_v1.csv`, 17,556 entities, 17,374 clusters; entities sharing a name or alias are never separated). Dev and test pairs are built per split. The original Gate 3 system list was scored once; the supplemental pass is separate.
- **Collisions:** a query that also equals a name or alias of another listed entry is kept, flagged `collision=true` with the ids, and held out of headline numbers (reported with and without).
- **What is not in it:** dates of birth, addresses, identifiers, vessels, aircraft. Only names, aliases and name parts.
- **Sensitive content:** the list names are real people and organizations that the US Treasury has sanctioned. Controls are synthetic recombinations, not real people; a recombined name can coincide with a real person by chance (checked only against the sanctions list).
- **Weak aliases** (OFAC `isLowQuality`: nicknames, noms-de-guerre) are excluded from the headline positives (D-007) and saved as a separate 100-pair 'confirm-only' set for each split.

## 3. Collection and generation
- **Source:** one source, the US Treasury OFAC enhanced SDN XML, data as of 2026-10-15, retrieved 2026-10-16 (D-006). Public domain as a US government reference publication; not legal advice. SHA-256 of the file is in `data/README.md` and every manifest.
- **Seeds:** `atlas.seeds.load_seeds` (Person and Organization entities; bidi-control characters stripped).
- **Queries:** programmatic, from `atlas.perturb` with a per-(seed, entity, category) random stream (`rng_for`), so any run is repeatable. No human labeling. A 50-pair gold slice (35 positives, 5 per category, and 15 negatives, 3 per panel kind), drawn from the test set and labelled by the owner alone, measures label noise; it is never used for tuning (D-007). It is labelled and reported in `docs/week3/GOLD_REPORT.md`.
- **Reproduce:** `make pairs` builds full-size dev data and `make verify` checks it; the frozen test analysis and its hashes are in `docs/REPRODUCE.md`. Preserve the existing test files rather than regenerating them. The manifests record seed, counts, and SHA-256 of the XML, split, code, and outputs.

## 4. Preprocessing
Bidi controls removed; names matched case-, punctuation- and spacing-insensitively (`norm_key`); aliases de-duplicated case-insensitively; native-script translations kept in two roles (`native_names` for the primary name's own translation, otherwise `native_alias`, D-013).

## 5. Uses
- **Intended:** comparing name-matching systems under perturbation: recall at a fixed false-positive rate with cluster-bootstrap intervals, and per-category results (descriptive; a category claim needs at least 100 pairs).
- **Not suitable for:** real screening or compliance decisions; measuring performance on real customer names (controls are recombined from sanctions-list tokens, which may make the false-positive rate read higher or lower than on real customers).

## 6. Known limitations
- Baseline definition matters: systems screen against the primary names **plus strong aliases and native-script names** (D-015), as a real screening list does, so on clean queries alias, native_alias and transliteration are near-exact lookups (Jaro-Winkler 100% on the prototype). Against primary names alone the same baseline scores 0% on them and 35% overall instead of 79%; that is reported only as a labelled list-coverage ablation.
- Seven of the eight categories are strings OFAC itself filed or simple rewrites of them, so clean-query results say little about disguised names; the separate 12-attack evaluation measures the generated disguises.
- For organizations the primary-name translation is often a translation of meaning, not letter-for-letter (D-013): report persons and organizations apart. `native_alias` is about 80% Cyrillic.
- Perturbations are rule-based and hand-written; some produce names a real person would not write. Defect reviews: `docs/week2/DAY10_DEFECT_REVIEW.md`, `DAY11_REVIEW.md`. Organization alias vs spelling_variant can overlap for legal-form-only differences.
- **Panel negatives are not all negatives** (D-023): the panel is negative by construction, and an audit of the dev panel estimates about 7.8% of its non-collision negatives are near-spellings of listed names. The original test panel audit covered 447 pooled rows; the owner accepted 48 same-entity labels, leaving 2,951 non-collision negatives for the original corrected-high analysis. The separate supplemental challenger pass added 10 new blind candidates; the owner confirmed they reviewed only the blind candidates without inspecting the key, accepted four more same-entity labels and six non-matches, all high confidence, then locked the combined labels before analysis. The supplemental corrected-high panel has 2,947 negatives. Some dev and supplemental labels began as model drafts accepted or edited by the owner; these are not independent multi-rater labels. See [the supplemental analysis](week7/SUPPLEMENTAL_CHALLENGERS.md).
- Label noise: the 50-pair gold slice is labelled (43 of 50 agree with the generator, `docs/week3/GOLD_REPORT.md`); with 50 pairs the overall interval is about 19 points wide, so it is a sanity check, not validation.

## 7. Distribution and maintenance
- **License:** Atlas-authored software and documentation are Apache-2.0; Atlas-generated benchmark material in `data/splits/`, `data/pairs/`, `data/train/`, and `data/audit/` is CC BY 4.0 to the extent Atlas holds rights. Raw OFAC files and public-domain facts are outside that grant. See [`data/LICENSE.md`](../data/LICENSE.md), the repository [`LICENSE`](../LICENSE), and D-035. A release package must carry source attribution and state that the benchmark is not validated for compliance use; that warning is not an extra license condition.
- **Versioning:** split `v1`; pairs are regenerated from (XML hash, split hash, seed, code hash). A new OFAC snapshot means a new split.
- **Maintenance:** this is a frozen 2026-10-15 OFAC snapshot, not a continuously refreshed screening list. Corrections can be raised through repository issues; any new source snapshot or changed label set should receive a new version and manifest rather than silently replacing the evaluated files.

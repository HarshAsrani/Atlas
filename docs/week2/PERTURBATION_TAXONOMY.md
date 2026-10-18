# Perturbation Taxonomy v1 (7 categories) (DRAFT, awaiting approval)

Each eval pair is `(query_name, list_name, label)`. `list_name` is a sanctions-list entry (seed from `data/raw/opensanctions/targets.simple.csv`, Person and Organization only). `label` = 1 if the query refers to the same entity, 0 otherwise. Examples use real list names.

| # | Category | What it tests | Label |
|---|----------|---------------|-------|
| 1 | exact | Baseline: no change | 1 |
| 2 | transliteration | Same name, different romanization or script | 1 |
| 3 | alias | A listed alias used instead of the primary name | 1 |
| 4 | common_name_fp | Different entity sharing common name tokens | 0 |
| 5 | typo | Small character-level errors | 1 |
| 6 | partial | Name with parts dropped or reordered | 1 |
| 7 | spelling_variant | Same name, plausible alternate Latin spelling | 1 |

## 1. exact (label 1)
Query equals the primary name, ignoring case and whitespace only.
- `Andrey Sergeyevich Puchkov` vs `Andrey Sergeyevich Puchkov`
- `Arsang Safe Trading Co.` vs `ARSANG SAFE TRADING CO.`

## 2. transliteration (label 1)
Query is the same name in a **different script** (Cyrillic, Arabic, Chinese, etc.) from the entry's own listed non-Latin aliases, as the query against the Latin primary name. Latin-to-Latin respellings are NOT transliteration; they are spelling_variant (category 7).
- `Сергей Иванович Неверов` vs `Sergey Ivanovich NEVEROV`
- `علی اکبر رشیدی بارجینی` vs `Aliakbar Rashidi-Barjini`
- `上海驰顺精细化工有限公司` vs `Shanghai Cishun Fine Chemical CO, LTD.`

## 3. alias (label 1)
Query is a listed Latin-script alias that is a genuinely different name: nicknames, former names, trading names, short forms. Respellings of the same name go in spelling_variant.
- `Miguelon` vs `Miguel Angel De Anda Ledezma`
- `LLC Inkor` vs `LIMITED LIABILITY COMPANY INKOR`

## 4. common_name_fp (label 0)
A different person or organization that shares common tokens with a listed entry (very frequent given name plus surname, or generic company words). Built by combining a listed entry's most common tokens with other tokens drawn from the list, then **checked against the whole list so the query is not itself a listed name or alias**.
- `Andrey Ivanov` vs `Andrey Sergeyevich Puchkov` (shared common given name only)
- `Shanghai Fine Chemical Co., Ltd.` vs `Shanghai Cishun Fine Chemical CO, LTD.` (generic words only)

Hard-negative variant: same surname, different given name and patronymic.

## 5. typo (label 1)
One or two character edits on the primary name: swap adjacent letters, drop, double or substitute a letter (keyboard-adjacent). Edits capped at about 15% of characters, first letter kept intact for half the pairs. Names under 5 characters are skipped.
- `Andrey Puchkov` -> `Andrey Puchkvo`
- `Arsang Safe Trading Co.` -> `Arsang Safe Tradnig Co.`

## 6. partial (label 1)
Query keeps enough of the name to still identify the entity: drop a middle or patronymic name, drop a legal suffix (LLC, Co., Ltd.), or reorder to `Surname, Given`. At least two tokens kept for persons. Single-token queries are excluded (those belong in common_name_fp territory).
- `Andrey Puchkov` vs `Andrey Sergeyevich Puchkov`
- `Puchkov, Andrey` vs `Andrey Sergeyevich Puchkov`
- `Arsang Safe Trading` vs `Arsang Safe Trading Co.`

## Rules shared by all categories
- Label 0 pairs are only created by common_name_fp. Add random-negative pairs (unrelated names) as a separate `control` split so they do not count as a seventh category.
- Every pair records `category`, `seed_id`, `schema` (Person or Organization) and the perturbation applied.
- Target mix for 200 pairs: roughly 25 each for the six match categories (150 positives) and 50 for common_name_fp. Real label balance to be settled by you.
- The 50-pair gold slice is stratified across these categories and hand-labeled by you.

## 7. spelling_variant (label 1)
Query is a different but legitimate Latin-script spelling of the same name, the kind produced by differing romanization habits or regional forms, not by a typing slip. Covers romanization variants (y/i, ey/ei, kh/h, ou/u, ee/i), added or dropped endings (a/e/ah/i), and doubled or single letters. Source: listed Latin aliases that differ from the primary name only in such ways, else a rule table applied to the name. Differs from typo (random error, not a form a real person would write) and from alias (different name).
- `Sergei Ivanovich NEVEROV` vs `Sergey Ivanovich NEVEROV`
- `Ali Akbar Rashidi-Barjini` vs `Aliakbar Rashidi-Barjini`
- `Rama Sharma` vs `Ram Sharma`
- `Valeria Smith` vs `Valerie Smith`
- `Mohammed Al-Khatib` vs `Muhammad Alkhatib`

## Collisions (decided)
If a typo, partial or common_name_fp query matches more than one listed entity, the pair is kept and flagged `collision=true` with the ids of all colliding entries. Collision pairs are held out of the headline 700-pair metrics and form a separate "ambiguous identity" test set, reserved for the later enrichment experiment (adding DOB, country, identifiers to disambiguate).

## Resolved boundaries
1. Dropped middle name = partial.
2. Native-script queries = transliteration.
3. Legal-suffix drop = partial.
4. Collisions are kept, flagged, and held out (see above).

## Implementation status (Day 9)

Code: `src/atlas/seeds.py` (load seeds, per-entry RNG), `src/atlas/perturb.py` (the functions).
Done: exact, transliteration, spelling_variant. Day 10: alias, common_name_fp, typo, partial.

Every function has the same shape, `perturb(seed, rng) -> (query, detail) | None`; `None` = this entry cannot produce the category.

| Category | How the query is made | Entries that qualify (seed 0) |
|---|---|---|
| exact | primary name, case set at random to same / UPPER / lower | 17,426 / 17,426 |
| transliteration | a random listed alias written in a non-Latin script; primary name must be Latin | 4,846 |
| spelling_variant | a listed Latin alias with the same token count and similarity >= 0.9 to the name, else one rewrite: Persons use a regex rule from `ANY_TOKEN_RULES` / `GIVEN_NAME_RULES`; Organizations swap a legal form via `LEGAL_FORM_GROUPS` | 11,934 |

17,426 = Person + Organization rows in `data/raw/opensanctions/targets.simple.csv` (vessels, wallets, aircraft removed).

Known limits (also written as comments in the code):
- transliteration uses only aliases the list already has, and only the non-Latin -> Latin direction. 4,846 entries is far more than the ~25-30 pairs needed, so no generator was built.
- spelling_variant rules are hand-written; given-name endings (Ram/Rama) apply to the first token only so surnames are not mangled (Smith -> Smitha). Organization aliases that swap a legal form for a *different* one (`GROUP` -> `PLC`) still pass the alias similarity filter; look for them in the gold-slice review.

### Reproducing
```
pip install -e ".[dev]"
python scripts/perturb_coverage.py --seed 0     # counts + examples; identical output on every run
python -m pytest
```
Randomness: no global RNG. `seeds.rng_for(seed, entry_id, category)` returns a generator seeded from that string (SHA-512 based, stable across machines and Python versions), so results depend only on the global seed, the entry and the category, never on row order or on which other entries/categories exist. The global seed is a command-line argument and will be stored in each generated pair file.

### Deferred decision: similarity measure
The spelling_variant alias filter uses `difflib.SequenceMatcher` ratio >= 0.9 (gestalt matching, not Levenshtein). Decision (Day 9): keep it until the 50-pair gold slice is hand-reviewed (Day 15). Then check how many gold spelling_variant pairs are wrong, and only if the filter is the cause, try a Levenshtein ratio (e.g. `rapidfuzz`) or a different cutoff.

### Legal forms (organizations)
`LEGAL_FORM_GROUPS` in `perturb.py` is a hand-written table of interchangeable writings:
Limited/Ltd, Company/Co, Corporation/Corp, Incorporated/Inc, Limited Liability Company/LLC/L.L.C./OOO, Joint Stock Company/JSC, Public Joint Stock Company/PJSC, Public Limited Company/PLC, Private Limited/Pvt Ltd, Anonim Sirketi/A.S., S.A. de C.V./SA de CV, S.A./SA, &/and.
- Rule: a swap changes the writing, never the legal type, so LLC and Ltd are never swapped (different entity types).
- Swapping within a group = **spelling_variant**. Dropping the form = **partial** (Day 10, reuses `legal_form_spans`).
- Matching ignores case, dots, trailing commas; the longest phrase wins (`Limited Liability Company`, not its inner `Company`); ALL-CAPS names stay ALL-CAPS.
- - **Absence also matches** (decision, Day 9): `Andreessen Horowitz` = `Andreessen & Horowitz` = `Andreessen and Horowitz Ltd`. So the table also lists forms with only one writing (GmbH, AG, KG, SAS, SARL, SRL, SpA, BV, NV, Ltda, FZE, FZCO, DMCC, SAL, EOOD, OOD, AO, CV, Pte Ltd, Sdn Bhd, de CV). They cannot be swapped, but `partial` (Day 10) will drop them, and the `&`/`and` connector, with label 1.
- Chosen from the data: most frequent final words in org names, and alias pairs differing only in that word.

Open items are tracked in [TODO.md](TODO.md).

### Rule removed
The given-name rule "add a final a" (Ram -> Rama) was removed because it produced non-names (Dmitry -> Dmitrya). Rama -> Ram (drop) and Valeria/Valerie stay. Ram -> Rama pairs should come from listed aliases.

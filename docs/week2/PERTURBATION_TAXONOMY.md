# Perturbation Taxonomy v1 (DRAFT, awaiting approval)

Each eval pair is `(query_name, list_name, label)`. `list_name` is a sanctions-list entry (seed from `data/raw/opensanctions_targets.simple.csv`, Person and Organization only). `label` = 1 if the query refers to the same entity, 0 otherwise. Examples use real list names.

| # | Category | What it tests | Label |
|---|----------|---------------|-------|
| 1 | exact | Baseline: no change | 1 |
| 2 | transliteration | Same name, different romanization or script | 1 |
| 3 | alias | A listed alias used instead of the primary name | 1 |
| 4 | common_name_fp | Different entity sharing common name tokens | 0 |
| 5 | typo | Small character-level errors | 1 |
| 6 | partial | Name with parts dropped or reordered | 1 |

## 1. exact (label 1)
Query equals the primary name, ignoring case and whitespace only.
- `Andrey Sergeyevich Puchkov` vs `Andrey Sergeyevich Puchkov`
- `Arsang Safe Trading Co.` vs `ARSANG SAFE TRADING CO.`

## 2. transliteration (label 1)
Query is a different romanization of the same name, taken from the entry's own aliases where one exists, else from a rule table (ey/ei, y/i, kh/h, ya/ia). Native-script aliases (Cyrillic, Arabic, Chinese) are also used as the query against the Latin primary name.
- `Sergey Ivanovich NEVEROV` vs `Sergei Ivanovich NEVEROV`
- `Сергей Иванович Неверов` vs `Sergey Ivanovich NEVEROV`
- `Aliakbar Rashidi-Barjini` vs `Ali Akbar Rashidi-Barjini`

## 3. alias (label 1)
Query is a listed alias that is NOT a pure respelling of the primary name (those go in transliteration). Nicknames, former names, trading names, short forms.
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
- Target mix for 200 pairs: roughly 30 each for categories 1 to 3 and 5 to 6 (about 150 positives) and 50 for common_name_fp. Real label balance to be settled by you.
- The 50-pair gold slice is stratified across these categories and hand-labeled by you.

## Boundaries that need your call
1. Is `Andrey Puchkov` (middle name dropped) partial, or alias? Draft: partial, because it is derived by rule and not listed.
2. Do native-script queries count as transliteration? Draft: yes.
3. Is a legal-suffix drop (LLC) partial? Draft: yes.
4. Should partial or typo ever be label 0 when the result collides with another listed name? Draft: such pairs are dropped.

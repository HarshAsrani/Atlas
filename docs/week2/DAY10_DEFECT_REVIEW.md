# Day 10: perturbation defect review (list only; fixes are Day 11)

Sample: 30 random outputs per existing category, drawn from **train entities only** (`data/splits/split_v1.csv`, seed 0). Dev and test were not looked at, so the review cannot tune on them. Counts are over all train entities. The counts come from a one-off probe over `CATEGORIES` that is not committed; rerun it before quoting these numbers again.

## Defects found

| # | Category | Defect | Size (train) | Example | Day 11 fix |
|---|---|---|---|---|---|
| 1 | spelling_variant | Legal-form swap changes nothing after matching (dots and commas are ignored by the key), so the "variant" is a duplicate of the name | 470 of 8,387 hits (5.6%) | `BELNEFTEKHIM USA, INC.` -> `BELNEFTEKHIM USA, INC` | Drop a swap whose normalized key equals the original's |
| 2 | spelling_variant | A rule replacement lowercases a capitalised first token, so the result is a non-name | 29 hits | `Khalifa ...` -> `halifa ...`, `Khan SAID` -> `han SAID` | Keep the case of the matched text in the replacement |
| 3 | spelling_variant | Surname-rule issue already known: `a\b` -> `ah` fires on surnames | seen in the sample, count not taken | `Hermes Alirio CASANOVA ORDONEZ` -> `...CASANOVAH...` | Day 11: apply given-name rules to the First Name part only (`name_parts`) |
| 4 | transliteration | Listed "non-Latin" alias mixes scripts (Latin `O` or `i` inside Cyrillic, Coptic letters). It is a homoglyph artifact in the source, not a script change | 175 of 3,926 candidate aliases (4.5%) | `TRANSSERVICE LLC` -> `OБЩЕСТВО С OГРАНИЧЕННОЙ ... ТРАНССЕРВИС` | Exclude mixed-script aliases from `transliteration` (they belong with the homoglyph attack) |
| 5 | transliteration | Listed alias is a different given name or a translated trade name, not the same name in another script | 2 of 30 sampled (rate not measured) | `Mohammad Mahdi ZAKER HOSSEIN` -> `حامد ذاکر حسین` (Hamed, not Mohammad); `A T S HEAVY ...` -> an Arabic trade name meaning "the yellow oasis" | Require the alias to match the name after transliteration, or accept it as a labelled 'translation' sub-type. Decide on Day 11 |
| 6 | spelling_variant | Rules and listed aliases are applied to every token, including middle names and the surname, while the given-name rules are first-token only. Korean order (surname first) breaks the first-token assumption | seen in the sample (e.g. `Song Hwa JONG` -> `Song Hwah JONG`) | known shortcut in `perturb.py` | Already noted in the code; leave until a Korean-order check is added |
| 7 | spelling_variant | Organization legal-form swaps across languages (`LLC` -> `OOO`, `JSC` -> `JOINT STOCK COMPANY`) are valid variants but are not respellings, and the taxonomy calls them spelling_variant | seen in the sample | `LLC TURBO KING` -> `OOO TURBO KING` | Keep; add a note in the taxonomy |
| 8 | exact | No defect found in the sample. Case-only changes are as specified | 0 | | none |

## Checks that passed

- `exact`: every output differs from the name only in case (sample of 30).
- `transliteration`: all sampled Latin-name entities pair with a native-script alias that is the same entity (apart from #5).
- `spelling_variant` rules: `ei`/`ey`, `ou`/`u`, `ov`/`off`, `kh`/`h` produce plausible spellings in the sample; the rest of the defects are the ones above.

## Notes for the seed audit (scripts/seed_audit.py)

- 1,494 names have leading or trailing punctuation (mostly trailing dots in `LTDA.`, `S.A.`); this is expected, not an error.
- 836 names contain a comma (organizations such as `..., INC.`); fine for the legal-form table.
- 3 names have a double space; the matcher collapses whitespace, so they are harmless.
- 15 primary names are shared by two entities (collisions); they stay together in the split (D-007).

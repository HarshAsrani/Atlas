# Native-script names: can a separate category be built reliably? (Day 12, D-013)

**Question.** Some listed non-Latin aliases are a different given name or a trade name, not the primary name in another script (Day 10 defect 5). Can code split these from true same-name native forms, reliably enough to report them as their own category?

**Answer.** Yes for the split, because OFAC's own XML does it; no for a finer label ("literal transliteration" vs "translation of meaning"), which code cannot decide for organizations.

## What the data says

OFAC puts the translations of one name inside one `<name>` element. The old loader flattened all translations into `aliases`, so the grouping was lost. Examples:

| Entity | XML structure | Old result |
|---|---|---|
| `Mohammad Mahdi ZAKER HOSSEIN` | primary `<name>` holds Latin + `محمد مهدی ذاکر حسین`. A second `<name>` (`ZAKER HOSSEIN, Hamed`) holds Latin + `حامد ذاکر حسین` | `حامد ...` (Hamed) was offered as the primary name's transliteration: wrong |
| `A T S HEAVY ... LLC` | primary `<name>` is Latin only. The Arabic belongs to the alias `ALWAHA ALSAFRA GENERAL TRADING L.L.C.` | the Arabic was offered as the primary name's transliteration: wrong |
| `FY INTERNATIONAL TRADING CO., LIMITED` | primary `<name>` holds Latin + `伊國際貿易有限公司` | correct by OFAC's grouping (the Chinese is a translation, not letters) |

## Measurements (seed 0, whole list)

- Old `transliteration`: 4,702 seeds. For **437 (9.3%)** every candidate belonged to another alias (always wrong); for 473 more the candidates were mixed, so a random pick could be wrong; 3,792 were clean.
- New `transliteration` (primary name's own translation): **4,265** seeds. New `native_alias` (strong non-Latin alias filed under another `<name>`): **910** seeds. These two counts came out of this analysis and out of the shipped code independently, and match.
- `native_alias` scripts, by translation: Cyrillic 807, Arabic 259, Chinese 52, other 14. 124 further native-script translations are weak aliases and are excluded (D-007).
- Per split, `native_alias`: train 626, dev 144 (58 persons, 86 organizations), test 140 (55, 85). `transliteration` dev 666 (335, 331), test 641 (321, 320).

## Independent check (Cyrillic only)

Romanize the Cyrillic (with `unidecode`, in a scratch install only: not a project dependency) and compare to the Latin primary name (difflib ratio):

| Group | Persons: share with similarity >= 0.6 (median) | Organizations (median) |
|---|---|---|
| Primary name's own translation | 100% of 1,460 (0.96) | 25.6% of 1,059 (0.41) |
| Other alias (strong) | 91.5% of 271 (0.79) | 8.6% of 537 (0.38) |

Reading: for persons the primary-name group is a literal transliteration in every case; the other-alias group is mostly a variant of the same name, with some real different names. For organizations the primary-name Cyrillic is mostly a translation of meaning ("LIMITED LIABILITY COMPANY" -> "ОБЩЕСТВО С ОГРАНИЧЕННОЙ ОТВЕТСТВЕННОСТЬЮ"), so its low letter similarity is expected and does not mean the pair is wrong.

Romanization is only reliable for Cyrillic. Arabic, Persian and Chinese could not be checked this way; for them the claim rests on OFAC's grouping alone.

## What this means for use

- Both labels are correct by OFAC's list: "this string is listed for this entity". Neither claims letter-for-letter equivalence.
- `native_alias` is not "a different name" in every case (a Belarusian name written in Russian script is close to a transliteration). The categories differ by how OFAC files the string, not by how the letters compare.
- Report persons and organizations separately. `native_alias` is about 80% Cyrillic, and persons alone are 58 dev seeds, below the 100-pair floor for a category claim (GATES.md).

## Not committed

The analysis script (it parses the XML a second time to get the grouping) and the `unidecode` check live in the session scratchpad only. The shipped code keeps the grouping as `native_names` in the seed, so the numbers above are reproducible from `scripts/perturb_coverage.py` (4,265 and 910) without them. The Cyrillic similarity table is not reproducible from the repo.

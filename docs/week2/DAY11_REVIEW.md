# Day 11: remaining perturbations and defect fixes

Scope (from [WEEK02](../weeks/WEEK02.md), Day 11): `alias`, `common_name_fp` with a collision check, `typo`, `partial`; use `name_parts` so given-name rules touch only the First Name; check ~300 spelling-variant names; drop bad rules. The Day 10 defects are fixed here too (see [DAY10_DEFECT_REVIEW.md](DAY10_DEFECT_REVIEW.md)).

## What was built

| Function | Rule | Qualifying seeds (17,556, seed 0) |
|---|---|---|
| `alias` | a listed Latin alias that is not a respelling of the name (a respelling = same token count and similarity >= 0.9) | 7,692 |
| `typo` | 1 or 2 keystroke errors (swap, drop, double, row neighbour), at most 15% of characters, first letter kept in half the pairs; Latin names of 5+ characters | 17,432 |
| `partial` | Person: drop a middle, patronymic or matronymic part (2+ tokens left), or reorder `Surname, Given`; Org: drop a legal form or `&`/`and` | 14,981 |
| `common_name_fp` | Person only: a seed's First Name with another listed surname; never the seed's own name or alias; up to 5 draws | 7,509 |
| `collisions` | other listed entries with the same normalized name or alias (flagged, not dropped) | 8 of the 7,509 queries collide |

Shared helpers: `seeds.norm_key` and `seeds.name_index` (the split uses the same key now).

`common_name_fp` needs every surname, so it is built once with `make_common_name_fp(seeds)`. The coverage script adds it to the category loop.

## Day 10 defects: before and after (train entities)

| Defect | Before | After | How |
|---|---|---|---|
| No-op legal-form swap (`INC` -> `INC.`) | 470 | 0 | a swap needs a writing with a different key |
| Rule lowercases a capital letter (`Khalifa` -> `halifa`) | 29 | 0 | `_match_case` keeps the case of the match |
| `a\b` -> `ah` hits surnames (`CASANOVA` -> `CASANOVAH`) | seen | 0 | `a\b` moved to given-name rules; given-name rules apply to First Name tokens only |
| Mixed-script aliases counted as transliteration | 175 in the list | excluded | `_one_script` check; transliteration hits in train: 3,258 |
| `oh`/`uh` rule fires on any token (`John` -> `Juhn`, `Mohan` -> `Muhan`) | seen | 0 | now `^moh(?=am)` and `^muh(?=am)`, so only the Mohammed family |

(Superseded on Day 12: transliteration is now 4,265 and spelling_variant 10,456, see [NATIVE_SCRIPT_ANALYSIS.md](NATIVE_SCRIPT_ANALYSIS.md) and D-013. The 10,529 below was taken before the last `moh`/`muh` tightening.)

Counts for the existing categories changed: transliteration 4,838 -> 4,702 (aliases written in mixed scripts no longer qualify); spelling_variant 11,962 -> 10,529. The drop comes from three fixes: a surname ending in `a` no longer gets the `a\b` rule, the `oh`/`uh` rule now needs `moh`/`muh` before `am`, and an organization whose only legal form has no different writing no longer gets a swap.

## Spelling-variant rule check (the ~300 names)

Sample: 300 spelling-variant outputs drawn at random (seed 0) from the rule path, train persons only.

| Rule | Judgement |
|---|---|
| `a\b` -> `ah` (given names: Fatima -> Fatimah, Veronica -> Veronicah) | kept; common in the list |
| `(?<=[^aeiou])a\b` -> `` (Rama -> Ram) | kept, given names only |
| `ov\b` -> `off` (Ivanov -> Ivanoff) | kept, surnames |
| `kh` -> `h`, `ou` -> `u`, `ey`/`ei`, `ai`/`ay`, `ia`/`ie`, `ie`/`ia` | kept: plausible transliteration variants in the sample |
| `oh` -> `uh`, `uh` -> `oh` anywhere in a token | **dropped** and replaced by `^moh`/`^muh` before `am`: the old rule made `John` -> `Juhn` and `Mohan` -> `Muhan` |

Checked by eye on about 40 of the 300 (the rest checked by the rule counts above, not individually). Known leftovers: `Muhsin` no longer maps to `Mohsin` (the `am` lookahead excludes it); the rules are still hand-written, and a non-name variant can still appear for an uncommon name.

## Tests

36 pass (was 25): `test_perturb.py` gained tests for each new category, the collision check, and regression tests for each Day 10 defect (surname rule, capital letter, no-op swap, mixed-script alias, `Moh`/`Muh`).

## Not done (kept for later)

- The "different name" transliteration aliases (Day 10 defect 5): not fixed; needs a decision on whether to keep them as a 'translation' sub-type.
- `alias` vs `spelling_variant` for organizations that differ only by legal form (`Ltd` vs `Limited` with the same token count): can land in either; checked in the gold-slice review.
- `common_name_fp` for organizations (generic-word queries): not written.
- Collision handling (holding flagged pairs out of the headline) is the pair builder's job, Day 12.

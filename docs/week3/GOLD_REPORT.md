# Gold slice: owner labels vs the generator (Day 20, diagnostic only)

50 test-set pairs, labelled by the owner alone from the two names (labels 1/0, free-text notes). `python scripts/gold_report.py`. Never used for tuning or selection (D-007).

**Agreement: 43 of 50 (86%, 95% Wilson 74-93%).** Seven disagreements, all with the owner reading what the two strings show:

| id | pair | generator | owner | why |
|---|---|---|---|---|
| G21, G35, G39 | Chinese company name vs an unrelated-looking English listed name | same (native_alias / transliteration) | different | OFAC lists the Chinese legal name and a trading name together; the two are not a transliteration of each other |
| G22, G24, G49 | alias vs primary name (MATAROMAX PTY LTD / MSD CAPITAL PTY LTD, MIBAZAARUMV / 3ZED INVESTMENT, SAINT PETERSBURG IMPERIAL LEGION / RUSSIAN IMPERIAL MOVEMENT) | same (alias) | different | real aliases of the same entity with no visible string relation |
| G41 | Faycal LOUW / Shaun LOUW | different (surname_hard) | same | "uncommon surname, an analyst should look" |

What it means:
- **Lookup categories are not label noise in the screening sense.** Name-unrelated aliases are on the screening list, so a system finds them by string lookup; they are correct positives for the task but cannot be judged from the pair alone. 6 of the 7 disagreements come from this. They stay in the sets (nothing is edited); a judge cannot be expected to link them, only the list lookup does.
- **`transliteration` is not always phonetic** (2 of 5 gold pairs): where OFAC pairs a Chinese legal name with an English trading name, the category is a translation or alias. Report the category as "native-script name of the same entity" and do not claim phonetic matching for it. No change to the sets (D-013 stands).
- **`surname_hard` negatives can include names an analyst would review** (G41, rare surname). This slightly overstates the false-positive cost; the panel is not changed.
- The owner's own type tags agree with the generator's categories, with the expected blurring: spelling_variant read as typo (2) or partial (3), alias read as partial (2: inverted or legal-form variants), native_alias read as transliteration (2) or partial (1).
- 50 pairs give an interval about 19 points wide; this is a sanity check, not proof the sets are clean.

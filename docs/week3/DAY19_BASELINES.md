# Day 19: string baselines on dev, clean and attacked

Dev set, seed 0. 699 clean pairs, 6,885 attacked rows (every applicable pair-and-attack combination), 2,997 negatives; collision rows held out. All systems screen against primary names plus strong aliases and native names (D-015). The false-positive threshold (1%) is set on the **clean** negatives panel (D-016). Intervals are 95% cluster-bootstrap over entities (2,000 replicates). Reproduce:

```
python scripts/score_systems.py --tag dev      # about 14 minutes (token-set is slow)
python scripts/report_baselines.py --tag dev   # about 5 minutes
```

The encoder (baseline 1) was trained on the owner's Mac (`docs/TRAIN_ENCODER.md`; batch 32, 2 epochs, 14.8 min) and scored with queries and list lowercased (D-017). Its rows are in the tables below.

## Overall: recall at 1% FPR

| system | clean recall (95% CI) | attacked pooled recall (95% CI) | threshold | negatives tied at it | attacked recall if ties split at random |
|---|---|---|---|---|---|
| Jaro-Winkler | 81.1 (77.9-84.5) | 22.5 (20.2-26.1) | 0.9500 | 3 | 22.9 |
| Jaro-Winkler + normalize | 81.1 (77.9-84.5) | 33.9 (31.8-37.0) | 0.9500 | 3 | 34.3 |
| token-set | 0.0 (0.0-0.0) | 0.0 (0.0-0.0) | 1.0000 | 186 | 5.9 |
| token-set + normalize | 0.0 (0.0-0.0) | 0.0 (0.0-0.0) | 1.0000 | 186 | 8.6 |
| encoder | 84.4 (81.6-87.4) | 41.8 (38.8-45.1) | 0.8723 | 1 | 41.8 |
| encoder + normalize | 84.4 (81.6-87.4) | 52.6 (49.7-56.1) | 0.8723 | 1 | 52.6 |

## What it says

1. **Attacks work.** Jaro-Winkler falls from 81.1% on clean queries to 22.5% on attacked ones, a 58-point drop, with intervals that do not come near each other.
2. **`normalize` is worth +11.4 points** (paired 95% interval +10.2 to +12.2), taking Jaro-Winkler to 33.9%. All of it comes from the three attacks it is built to undo: homoglyph 23 → 73, zero-width 44 → 80, unicode 28 → 77. On the other nine it changes nothing, by construction. This is why D-016 item 14 asks that the Gate 2 comparator keeps `normalize` (a comparator without it would be a strawman).
3. **The headroom is in the structural attacks.** Jaro-Winkler, with or without `normalize`, recovers almost nothing from reorder (4%), middle truncation (5%), flooding (3%), inversion (3%) or abbreviation (13%). It is order-sensitive and length-sensitive. Those are the cases an encoder or a judge could win.
4. **On clean queries the lookup categories are solved and the rest are not.** Exact, transliteration, alias and native_alias are 100% (they are strings on the screening list). Spelling variants 73.7%, typos 74.0%, partial names only 20.0%.
5. **Token-set cannot operate at 1% FPR here.** 186 of 2,997 negatives (6.2%) score exactly 1.0, because token-set gives a perfect score whenever one name's words are a subset of the other's, and the panel's names are built from words of listed names. The threshold therefore sits at 1.0 and strict recall is 0%. Splitting the ties at random gives 5.9% (8.6% with `normalize`). It is reported and not used as a comparator. This is the tie case D-015 watch item 1 describes; for Jaro-Winkler only 3 negatives tie at its threshold and strict and randomized recall differ by 0.4 points, well under the 2-point trigger.
6. **The three held-out attacks** (homoglyph, phonetic, flooding) are not different in kind for these string systems, which are not trained. Their gap against the other attacks matters for the encoder (18.0 vs 23.9 raw, 33.0 vs 34.1 normalized, for Jaro-Winkler).

## By attack: attacked recall (strict)

| attack | rows | Jaro-Winkler | Jaro-Winkler + normalize | token-set | token-set + normalize |
|---|---|---|---|---|---|
| homoglyph* | 499 | 23.0 | 73.1 | 0.0 | 0.0 |
| zero_width | 699 | 44.3 | 79.5 | 0.0 | 0.0 |
| unicode_norm | 582 | 28.2 | 77.3 | 0.0 | 0.0 |
| translit_collapse | 563 | 35.3 | 35.9 | 0.0 | 0.0 |
| reorder | 668 | 4.0 | 4.0 | 0.0 | 0.0 |
| middle_truncation | 517 | 5.2 | 5.2 | 0.0 | 0.0 |
| affix_strip | 208 | 33.7 | 33.7 | 0.0 | 0.0 |
| phonetic* | 473 | 34.5 | 34.5 | 0.0 | 0.0 |
| abbreviation | 610 | 12.6 | 12.6 | 0.0 | 0.0 |
| legal_suffix | 699 | 50.5 | 50.5 | 0.0 | 0.0 |
| flooding* | 699 | 3.3 | 3.3 | 0.0 | 0.0 |
| inversion | 668 | 2.7 | 2.7 | 0.0 | 0.0 |
| held-out attacks, pooled | 1,671 | 18.0 | 33.0 | 0.0 | 0.0 |
| other attacks, pooled | 5,214 | 23.9 | 34.1 | 0.0 | 0.0 |

\* held out of encoder and SFT training (D-016). Per-attack figures are descriptive, with no intervals; the pooled rows weight each attack by how many pairs it applies to.

## By category: clean recall (strict)

| category | pairs | Jaro-Winkler (= with normalize) | token-set |
|---|---|---|---|
| exact | 100 | 100.0 | 0.0 |
| transliteration | 100 | 100.0 | 0.0 |
| spelling_variant | 99 | 73.7 | 0.0 |
| alias | 100 | 100.0 | 0.0 |
| native_alias | 100 | 100.0 | 0.0 |
| typo | 100 | 74.0 | 0.0 |
| partial | 100 | 20.0 | 0.0 |

## Interim power rerun on attacked queries (string systems only)

`python scripts/power_check.py --tag dev --systems jw_norm,lev_norm` (about 25 minutes). Pilot: Jaro-Winkler + normalize on the 6,885 attacked rows (recall 33.9%); second matcher: Levenshtein + normalize (33.3%), which disagrees with it on 13.7% of positives. Planned size 700 positives and 3,000 negatives, 80% power, 95% paired cluster bootstrap.

| disagreement | smallest detectable gain | power at the gains tried |
|---|---|---|
| half, 6.9% | 3 points | 17% at 1, 55% at 2, 83% at 3 |
| measured, 13.7% | **4 points** | 55% at 3, 83% at 4, 95% at 5 |
| double, 27.4% | **6 points** | 26% at 3, 74% at 5, 94% at 6 |

Same conclusion as the clean-query check (D-008): not above 5 at the measured disagreement, so the thresholds stand; at twice the disagreement the smallest detectable gain is 6, above 5. **This is an interim result**: both systems are string matchers, and the one that counts uses the real encoder as the second system and the better baseline as the pilot (GATES.md prerequisite). Each simulated unit draws one random attacked row, which is conservative.

## Limits

- Dev only. Nothing here touches the test set, and the thresholds are set on the dev panel.
- The threshold comes from the **clean** panel; false positives under attack are not measured (a Week 9 item).
- Pooled attacked recall weights attacks by coverage (affix_strip has 208 rows, zero_width 699). The Gate 2 comparison pools this way, as pre-registered; the per-attack and spelling/typo/partial views are descriptive (D-015).
- No encoder, no 1.5B model, no frontier API yet (Day 20), and no gold labels.

## Encoder (baseline 1), added after the owner's Mac run

Lowercased scoring (D-017). The first, unfolded scoring had exact recall 57% (case-only differences missed) and is superseded.

- **The Gate 2 comparator is the encoder with `normalize`: 52.6% attacked (49.7-56.1)**, about 19 points above Jaro-Winkler with `normalize` (33.9%). `normalize` adds +10.8 (+10.2 to +11.5) for the encoder.
- **Strong on structure:** reorder 79, inversion 76, affix_strip 62, abbreviation 41, partial names 75% (Jaro-Winkler 20). **Weak:** typo 39% on clean queries (Jaro-Winkler 74), middle_truncation 16, phonetic* 23, flooding* 3, legal_suffix 54 (about equal to Jaro-Winkler's 51).
- **Held-out attacks:** 15.0% raw / 31.2% normalized against 50.4 / 59.4 on the trained-on attacks. The encoder learned the attacks it saw; `normalize` rescues the homoglyph part only.
- Exact, transliteration, alias, native_alias: 100% (strings on the list). Spelling variants 76.8 (Jaro-Winkler 73.7).

### Power rerun with the real encoder (`python scripts/power_check.py --tag dev --systems jw_norm,encoder_norm`)

| disagreement | smallest detectable gain | power at the gains tried |
|---|---|---|
| half, 17.8% | 5 points | 52% at 3, 71% at 4, 87% at 5 |
| measured, 35.7% | **6 points** | 64% at 5, 90% at 6 |
| double, 71.3% | 8 points | 65% at 7, 86% at 8 |

The two systems disagree on 35.7% of attacked positives and the smallest detectable gain is 6 points, **above 5**. This is a proxy: the pilot is Jaro-Winkler vs encoder, not encoder vs a judge, which does not exist yet. The D-008 rule is therefore **not applied yet**; it is applied on Day 21 with the pair that matters (encoder with `normalize` as the pilot, the best judge variant as the second system). If that run also says more than 5, Case A becomes that value and Case B scales with it. Until then, plan on 6 as the likely Case A bar.

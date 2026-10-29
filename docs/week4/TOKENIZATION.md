# Week 4: tokenization study (dev only)

Run by the owner on the Mac, 2026-10-28 (`python scripts/tokenization_study.py`, transformers 5.20.2; steps in [../RUN_TOKENIZATION.md](../RUN_TOKENIZATION.md)). Output: `data/results/tokenization.json`. Tokenizers: `Qwen/Qwen3.5-2B` (judge) and `paraphrase-multilingual-MiniLM-L12-v2` (encoder). No model weights, API or test data.

## Setup
62 dev names per script (4 scripts reached the 30-name floor: Latin, Cyrillic, Arabic, Han; the plan said 6-8, so the study covers four). "Broken" = a token that is a fragment of a split character (byte-level pieces) or `[UNK]`. Inflation = tokens of the attacked name over tokens of the clean name.

## Results
| script | judge tokens/name | judge tokens/word | encoder tokens/name | encoder tokens/word | broken (judge / encoder) |
|---|---|---|---|---|---|
| Latin | 10.2 | 2.75 | 10.2 | 2.66 | 0 / 0 |
| Cyrillic | 17.4 | 4.23 | 14.9 | 3.52 | 0 / 0 |
| Arabic | 8.6 | 2.26 | 7.5 | 1.96 | 0 / 0 |
| Han | 4.7 | 4.18 | 6.2 | 5.64 | 2.1% / 0 |

| character-level attack (Latin names) | judge inflation | encoder inflation | same tokens as clean after `normalize` |
|---|---|---|---|
| homoglyph | 1.28x | 1.27x | 100% (both) |
| zero_width | 1.56x | 1.24x | 100% (both) |
| unicode_norm | 1.61x | 1.00x | 100% (both) |

Per attack, over all 12 attacks on the dev attacked queries (mean token inflation, judge / encoder): flooding 1.41 / 1.40, homoglyph 1.32 / 1.31, unicode_norm 1.50 / 1.01, zero_width 1.47 / 1.22; middle_truncation 0.74 / 0.72 and affix_strip 0.79 / 0.74 shrink the name.

## Reading (descriptive, 12 attacks, 62 names per cell)
- **Cyrillic costs more tokens than Latin**: 1.7x per name for the judge's tokenizer and 1.45x for the encoder's. The judge's tokenizer splits a Han name into byte pieces in 2.1% of its tokens; the encoder's vocabulary has them whole.
- **The encoder's tokenizer already folds `unicode_norm` attacks** (1.00x): it applies Unicode compatibility folding itself. The judge's tokenizer does not (1.61x). Homoglyphs and zero-width characters inflate both.
- **`normalize` restores the clean token sequence exactly** for all three character-level attacks and both tokenizers (100% of 62 names each). That matches the normalize gain seen in the Day 19 reports.
- **Token inflation does not explain the per-attack recall drops.** Spearman correlation between an attack's mean inflation and the clean-minus-attacked recall of a system: encoder system 0.10 (judge tokenizer) and 0.29 (encoder tokenizer), Jaro-Winkler -0.27 and -0.15, Qwen judge -0.57 and -0.29. With 12 points none is reliable, and the Qwen value has the wrong sign for a tokenization story. The largest drops (middle_truncation, flooding) come from removing or adding name content, and middle_truncation makes the token count smaller, not larger.
- **Limits.** Four scripts, 62 names each; one run; correlations over 12 attacks. The token counts are a proxy for how hard a name is to read, not a measurement of the models' internals.

## What it changes
Nothing in the gates. It supports keeping `normalize` as a first defence, and says the Week 4-7 hardening should target attacks that change name content (truncation, flooding, reordering) rather than tokenization. A figure for the write-up (tokens per name by script, and inflation by attack) can be drawn from `tokenization.json`.

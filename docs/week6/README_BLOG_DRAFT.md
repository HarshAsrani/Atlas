# Blog draft 1: Building an adversarial evaluation for name matching

**Status:** working draft for the Hugging Face blog. This covers evaluation design and development-set baselines. It is not a release announcement. The owner plans to activate Hugging Face PRO when the article is ready; verify a confirmed email and publishing access before posting (D-026). D-035 records the code and generated-data licenses.

## A benchmark should make easy wins hard

Name matching is deceptively easy to evaluate. Exact spellings reward lookup. A random negative set can make false-positive rates look reassuring while missing the hard cases that matter. And if two names from the same entity leak across train and test, a model can memorize what the evaluation is supposed to measure.

Atlas is a small, public-data study of those problems. We use the US Treasury's enhanced SDN XML snapshot dated 2026-10-15, retrieved 2026-10-16. The benchmark is not a collection of real customer queries: it pairs public listed names with programmatically generated variants and synthetic controls recombined from OFAC name tokens.

## Split entities before creating examples

The 17,556 Person and Organization entities are split 70/15/15 into train, development, and test groups. Entities sharing a normalized name or alias are clustered before splitting, so a known duplicate cannot land on opposite sides of the split. The split contains 17,374 clusters; the 124 multi-entity clusters stay intact.

Each development and test set has 700 positive pairs across seven name-variation categories, plus a 3,000-name negative panel. The adversarial evaluation adds 12 attacks, including truncation, flooding, transliteration collapse, homoglyph substitution, and Unicode changes. Three attacks—flooding, homoglyph, and phonetic variation—are held out of encoder training. Collisions are tracked and excluded from headline metrics.

The controls are deliberately synthetic. They are useful for repeatable comparisons, but they are not a substitute for representative customer data. The 50-pair manually checked gold slice is also a sanity check, not broad validation: 43 labels agreed with the generator, and its interval is wide.

## Audit the negatives, then say what the audit means

The negative panel is negative by construction, but some generated names closely resemble actual listed entities. A blind pooled audit found 64 high-confidence or owner-labelled near-matches among the 2,997 non-collision development negatives. We report the original panel and a corrected-high panel with those rows removed. An all-flagged-removed panel is a sensitivity analysis.

The corrected labels have an important provenance limit: some labels began as model drafts, and the owner accepted the full set. They are not independent annotations from multiple reviewers. On the later frozen test pass, the blind review covered 447 pooled rows; the owner accepted 48 same-entity labels, which were removed from the corrected-high panel. The test audit and hashes are in the run manifest.

## What the development baselines said

At the pre-registered 1% false-positive operating point on the corrected-high development panel, the normalized encoder reached 54.7% attacked recall. The zero-shot Qwen3.5-2B judge reached 24.7%, a paired difference of -30.0 points (95% entity-cluster bootstrap CI: -35.8 to -22.3). That supported the pre-registered Case B path: harden the encoder, and report the language-model judge as a comparator. The six-level OpenAI judge score could not resolve a 1% operating point, so its result is not interchangeable with that comparison.

We use recall at a fixed 1% FPR and resample entities, not individual generated pairs, for confidence intervals. The panel audit, alias-aware candidate list, and strict threshold convention all affect the estimate; they are part of the method, not footnotes.

## Three studies that changed how we read the benchmark

### Tokenization: normalization matters, but token counts do not explain recall

The dev-only tokenization study covered 62 names in each of four scripts (Latin, Cyrillic, Arabic, and Han), not the six to eight originally planned. Cyrillic names averaged 17.4 Qwen tokens and 14.9 encoder tokens, compared with 10.2 for both on Latin names. The Qwen tokenizer split Han names into byte pieces for 2.1% of tokens; the encoder tokenizer did not.

Unicode normalization was the clearest tokenizer-specific pattern: on these examples the encoder tokenizer already produced the clean token sequence for the `unicode_norm` attack, while Qwen token counts rose by 1.61×. Applying Atlas normalization restored the clean token sequence for the tested homoglyph, zero-width, and Unicode-normalization variants. But token inflation did not track recall drops across the 12 attacks; with only 12 attack-level observations, the correlations are descriptive and unstable. Truncation and flooding change the available content, not merely its tokenization. The practical lesson is to preserve normalization and keep testing content-destroying attacks separately.

### Contamination: no flag, with a ceiling caveat

We compared the OpenAI judge on 300 real dev entities and 300 fictional names recombined from train-set OFAC tokens. Across both groups, 8,508 positive query/name pairs were judged with five samples per pair. Hit rates were 98.98% for real names and 99.23% for fictional names: a difference of -0.25 points (95% CI -0.65 to +0.12). Negative control pairings had a 0% Yes rate in both groups, so the probe's controls behaved as intended. The pre-set rule did not flag a real-name advantage.

This is not proof that training-data contamination is absent. Both hit rates are near 99%, leaving little headroom to reveal a difference, and the probe tests direct name matching rather than performance at the 1%-FPR operating point.

### Router: a useful curve, not a production result

A dev-only cascade replay used the older `encoder_v1` shortlist, which is aligned with the zero-shot judge scores. A 20% class-balanced uncertainty band reached 63.7% attacked recall at 0.99% FPR, compared with 54.7% for encoder-only. At that band, the estimated judge share was 5.35%, 5.61%, and 6.79% under illustrative positive prevalences of 0.1%, 1%, and 5%. At 1% prevalence, that is about 56 judge queries—or 281 candidate-pair scores—per 1,000 screened names.

The same development examples selected the band and judge threshold, so the measured gain is optimistic. The candidate shortlist does not match the frozen hardened encoder, and no routed serving latency or dollar cost has been measured. This is a prototype for choosing the next experiment, not a selected policy or a deployment forecast. The full prevalence and accounting rules are in [the reweighting protocol](REWEIGHTING_PROTOCOL.md).

## What we learned about evaluation

1. Split entities before generating perturbations; string-level splitting is not enough.
2. Audit the negative panel. Label provenance must travel with corrected metrics.
3. Report difficult attacks individually. A pooled score can hide a system's failure mode.
4. Treat tokenization and contamination probes as bounded diagnostics, not causal explanations.
5. Show prevalence scenarios without pretending the benchmark's class balance is a deployment prior.
6. Measure serving cost and latency before calling a dev router efficient.

## Reproduction and source records

The data snapshot, split, generation, and limitations are documented in [`data/README.md`](../../data/README.md) and [`docs/DATASHEET.md`](../DATASHEET.md). Frozen commands and result files are listed in [`docs/REPRODUCE.md`](../REPRODUCE.md). The decisions and Gate 2 criteria are in [`DECISIONS.md`](../DECISIONS.md) and [`GATES.md`](../GATES.md). Supporting records: [tokenization study](../week4/TOKENIZATION.md), [contamination design and result](../DECISIONS.md#d-025-contamination-probe-design-week-4-written-before-the-run-2026-10-27), and [router prototype](ROUTER_PROTOTYPE.md).

**Before publication:** verify links, eligibility, and license attribution, and keep this post separate from the test-results post. Do not turn dev-only router or probe findings into deployment or model-memory claims.

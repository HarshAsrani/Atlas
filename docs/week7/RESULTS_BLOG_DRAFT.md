# Blog draft 2: What held up when we tested the hardened encoder?

**Status:** working draft for the Hugging Face blog. This reports the frozen Gate 3 result. It is not published. The owner plans to activate PRO when the article is ready; verify publishing access and the D-035 license attribution before posting.

## A frozen test, not a model-selection round

Atlas evaluates whether multilingual name-matching systems recognize generated variants of listed names while keeping false positives low on a hard negative panel. The development results led us to Case B: harden the encoder and report the language-model judges as comparators. We froze the final encoder configuration and three seeds before touching the test scores. The test set was scored once; the analysis below uses those frozen files and the fixed blind-audit labels.

The test data comes from the US Treasury OFAC enhanced SDN XML snapshot dated 2026-10-15. The 700 positive test pairs are generated variants, not 700 independent real-world customers. The negative panel is also synthetic. Names sharing entities or aliases were clustered before the 70/15/15 split. The test panel originally contained 2,999 non-collision negatives. After the frozen systems were scored, a blind pooled audit found 48 same-entity rows among 447 candidates; removing them produced the corrected-high panel of 2,951 negatives. The owner accepted the full blind-sheet review. Those labels should not be described as independent multi-rater ground truth.

## The primary result

At 1% FPR on the corrected-high panel, the hardened encoder achieved **68.4% mean attacked recall** across three seeds (SD 1.1 points; range 67.6–69.6). Mean clean recall was **93.5%**. The earlier normalized encoder reached 57.6% attacked recall (95% CI 54.6–60.8), so the frozen hardening recipe improved the estimate by 10.8 points on average. Every seed's paired gain interval was above zero:

| Seed | Attacked recall | Gain over earlier encoder (paired 95% CI) | Clean recall |
|---|---:|---:|---:|
| 0 | 69.6% | +12.0 points (+7.5 to +14.3) | 93.9% |
| 1 | 67.6% | +10.0 points (+5.9 to +12.7) | 93.0% |
| 2 | 68.0% | +10.4 points (+6.4 to +13.9) | 93.6% |

The headline is the mean over all three seeds, not the highest seed. Intervals resample entities in 2,000 bootstrap replicates, keeping related examples together. The evaluation reports the operating point on the fixed benchmark panel; an operational threshold still needs separate validation data.

## Where the model still fails

The gains are uneven. The three attacks held out of training—flooding, homoglyphs, and phonetic variation—reached 44.9% recall pooled, while the other attacks reached 76.0%. The 31.1-point gap is a warning against summarizing the result as general robustness.

| Attack | Recall at the reported operating point |
|---|---:|
| Unicode normalization | 92.0% |
| Homoglyphs (held out) | 90.9% |
| Zero-width characters | 90.8% |
| Inversion | 89.7% |
| Reordering | 89.1% |
| Legal suffix | 82.0% |
| Affix stripping | 81.1% |
| Abbreviation | 56.5% |
| Transliteration collapse | 52.0% |
| Middle truncation | 40.9% |
| Phonetic (held out) | 40.2% |
| Flooding (held out) | 15.4% |

Flooding remains the largest gap, and phonetic variation and truncation remain difficult. The model is better than its predecessor on the benchmark, but this experiment does not establish that it is ready for real screening.

## Comparators answer different questions

On the corrected-high test panel at 1% FPR, Jaro-Winkler with normalization reached 36.3% attacked recall, the earlier encoder 57.6%, and zero-shot Qwen3.5-2B 22.2%. These systems' test scores were frozen with the same panel and metric.

The API judge illustrates why operating points matter. Its vote-share output has only six levels and cannot resolve 1% FPR. At its next usable point it reached 92.8% recall, but FPR was 11.7% on the corrected-high panel (13.1% on the original panel). That is not an apples-to-apples win over a system measured at 1% FPR. It also is not the pre-registered Gate 3 headline.

## A separate challenger follow-up

We later scored three five-epoch mmBERT encoder seeds and two saved Qwen SFT adapters in one separately authorized supplemental test pass. The owner reviewed 10 newly pooled negative candidates using only the blind sheet and model draft suggestions, without inspecting the key, then accepted four more same-entity labels. The new corrected-high panel has 2,947 negatives; the original Gate 3 panel had 2,951. These are owner-accepted, model-assisted judgments, not independent multi-rater labels.

At the same 1% panel-FPR rule, mmBERT averaged **76.9% attacked recall** across three seeds (SD 0.9 points; range 76.0–77.8). On one shared D-028 encoder top-five shortlist, the one-epoch Qwen SFT adapter reached **86.5%**, and the three-epoch adapter **86.3%**. The three-minus-one difference was −0.1 points (paired 95% CI −2.2 to +2.2), so the dev advantage from training three epochs did not replicate at this test operating point. The original D-028 seed-0 pipeline reached 69.6% on this new panel. This follow-up compares frozen end-to-end pipelines; it does not replace the original three-seed Gate 3 headline.

The Qwen result changes the broader research story: after label-only LoRA fine-tuning, a Qwen judge over a hardened encoder shortlist performed strongly on this synthetic benchmark. The matched dev comparison supports an SFT gain over zero-shot Qwen. This supplemental test did not include a zero-shot Qwen control on the D-028 shortlist, so the test gain over the encoder alone cannot be attributed to SFT in isolation. Qwen's model/tokenizer commit was adopted for supplemental scoring after adapter training; the exact historical training revision is unverified. We have no matched latency or cost measurement for this judge path, and flooding remains difficult even here (54.3% one epoch; 48.9% three epochs). The [supplemental analysis](SUPPLEMENTAL_CHALLENGERS.md) includes per-attack values, paired intervals, audit files, and hashes.

## What changed, and what did not

The final encoder combines the A2 hard-negative and attack-mix training recipe with whole-list token-set fusion at weight 0.25. It uses the multilingual MiniLM base model and three random seeds. The recipe improved attacked recall across all three seeds; the small seed spread does not erase the larger limitation on held-out attacks.

The analysis does not select a new configuration, tune from the test set, or change the frozen weights. We have not yet measured a complete routed system's cost and latency. A dev-only router replay used an older encoder shortlist, so it cannot support claims about the Gate 3 model's serving trade-off.

## Reproduce and inspect

- [Gate 3 tables and audit provenance](../GATES.md)
- [Frozen test analysis and artifact hashes](../REPRODUCE.md)
- [D-028 frozen configuration](../DECISIONS.md)
- [Hardened encoder model-card draft](MODEL_CARD.md)
- [Supplemental mmBERT and Qwen challenger analysis](SUPPLEMENTAL_CHALLENGERS.md)
- [Test run manifest](../../data/results/test_run_manifest.json)

The score files, audit labels, and run manifest are preserved. Do not rerun a test scorer or API judge. The test analysis itself is reproducible from those frozen files.

**Before publication:** verify all links, confirm the model and dataset release terms, confirm Hugging Face publishing eligibility, and keep the held-out-attack gap and the synthetic-data limitation prominent.

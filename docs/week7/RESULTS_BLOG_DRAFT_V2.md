# What happened when we changed the names?

**Second draft · updated 2026-11-14.** Intended for the Hugging Face blog. This is a local draft, not a published result or a compliance tool. The [formal Gate 3 report](../GATES.md), [supplemental challenger report](SUPPLEMENTAL_CHALLENGERS.md), and [warm endpoint study](../week10/DEPLOYED_MEASUREMENT.md) are the records behind the numbers.

A screening system can look great on names that are written exactly as they appear on a list. Our question was what happens when someone changes the name: swaps letters for lookalikes, drops a middle name, compresses a transliteration, or adds a flood of extra words.

We tried three approaches. First, we hardened a multilingual MiniLM encoder and committed to its configuration before the original test pass. Later, we froze a separate comparison with a larger mmBERT encoder and a small Qwen judge fine-tuned to answer Yes or No. The results changed our view of which approach is most promising. They also showed why a single score is an incomplete answer.

## The test we built

We started with an October 2026 snapshot of the [US Treasury OFAC SDN list](https://ofac.treasury.gov/sanctions-list-service). We split entities, along with names and aliases that connect them, across train, dev, and test. The test set has 700 generated positive name pairs. Applying 12 name-changing attacks produced 6,864 noncollision attacked queries for the final comparison. A separate panel contains 2,999 noncollision names built to look like hard nonmatches. These are generated examples, not a sample of real customers.

We score at **1% false-positive rate on that panel**: each system gets a threshold that flags no more than about one in 100 of its panel negatives, and we measure how many changed positive names it catches. Related queries are grouped by entity when we calculate confidence intervals. The panel is imperfect—some supposed nonmatches are actually plausible variants of listed names—so we asked the owner to review candidates in a blind sheet before finalizing the corrected panels. The labels were owner-accepted, sometimes with model draft suggestions; they are not independent judgments from several analysts.

This setup makes the comparison repeatable. Its threshold is a benchmark operating point, **not** a threshold to copy into a real screening system.

## First, the hardened encoder

Our development results pointed to hardening the encoder. We trained three seeds of the same MiniLM recipe, mixed in harder training examples, and combined the embedding score with a small token-set score. We fixed that recipe before scoring the original test set.

On the first corrected panel, the three seeds caught **68.4%** of attacked names on average at 1% panel FPR. Their results ranged from 67.6% to 69.6%; clean-name recall averaged **93.5%**. The earlier normalized encoder caught 57.6% of attacked names. Every hardened seed improved on it in the paired comparison.

The average hides a sharp weakness. We kept flooding, homoglyphs, and phonetic changes out of encoder training. Across those three attack types, recall was **44.9%**, compared with **76.0%** for the other attacks. Flooding—padding a name with extra content—was worst at **15.4%**. That is useful to know before anyone calls the system robust.

## Then we tested mmBERT and fine-tuned Qwen

The original Gate 3 result was already recorded when we explored stronger models on dev. We then fixed the challenger models, inputs, scoring rules, and audit process for **one separate supplemental test pass**. It used the same positive test queries, followed by review of 10 newly pooled negative candidates. Four were accepted as same-entity matches, leaving **2,947** negatives in the new corrected panel. The original panel had **2,951** after its earlier audit. We keep the two panels and their reports separate.

Here is the supplemental pass at the same 1% panel-FPR rule:

| System | Attacked recall | Clean recall | Recall on the three encoder-held-out attacks |
|---|---:|---:|---:|
| Original MiniLM, seed 0 | 69.6% | 93.9% | 46.4% |
| Five-epoch mmBERT, three-seed mean | **76.9%** | 97.1%* | 57.5%* |
| Qwen LoRA, one epoch, MiniLM top five | **86.5%** | 98.4% | 74.6% |
| Qwen LoRA, three epochs, same top five | **86.3%** | 98.6% | 72.7% |

*The mmBERT clean and held-out values are averages of the three seed values in the [supplemental report](SUPPLEMENTAL_CHALLENGERS.md); the report's main headline is its 76.9% attacked-recall mean (SD 0.9 points, range 76.0–77.8). No best seed was picked from test.*

mmBERT was fully fine-tuned as a bi-encoder for five epochs using the existing training triplets. It searches the full list. Qwen was trained differently: a label-only LoRA adapter learned to judge a query against a listed name. The frozen MiniLM encoder first retrieves five candidate names; Qwen scores those pairs. So Qwen's number describes the **whole shortlist-plus-judge pipeline**. It cannot recover a true match missing from that top five.

On this same supplemental panel, the one-epoch Qwen pipeline beat the original MiniLM seed-0 system by **16.8 percentage points** in attacked recall (paired 95% CI **14.2 to 20.9** points). The mmBERT seeds also each beat that seed-0 comparator, with paired gains between **6.3 and 8.2 points**. These are meaningful benchmark results. They do not choose a deployment winner; Qwen needs a second model pass, and the later serving study measured that tradeoff separately.

## More training did not buy us more recall

Three Qwen epochs looked better than one on dev. On the corrected supplemental test panel, the order flipped slightly: **86.3% versus 86.5%**. The paired difference was **−0.1 points**, with a 95% interval from **−2.2 to +2.2**. We cannot claim that the longer run helped at this operating point. Both adapters are reported; neither was chosen as a test winner.

The matched dev comparison shows that SFT helped Qwen relative to zero-shot Qwen on the *same* D-028 shortlist. We did not score that zero-shot control on the supplemental test shortlist. The test comparison therefore tells us how the saved pipelines performed, not exactly how much of Qwen's test gain came from fine-tuning alone. The original Qwen training run also did not record the exact base-model revision; we pinned a reference revision for the supplemental scoring and state that provenance limit in the [reproduction guide](../CHALLENGER_REPRODUCE.md).

## What happened when we served the complete paths

We deployed a research endpoint on an L4 and sent the same 300 dev names through five paths: MiniLM alone, mmBERT alone, both always-on Qwen adapters after MiniLM retrieval, and a path that called three-epoch Qwen only near MiniLM's cutoff. Each path completed a serial pass and separate passes at 1, 4, 8, and 16 concurrent clients, with no request errors.

At 16 clients, MiniLM completed **11.35 requests/s** with **823/1,516 ms p50/p99** client latency. mmBERT completed **9.43/s** at **970/1,746 ms**. The one- and three-epoch always-on Qwen paths completed **7.46/s** at **1,235/2,225 ms** and **4.37/s** at **2,087/3,872 ms**, respectively. The near-cutoff path sent **76 of 300 names** to Qwen and completed **7.46/s** at **1,280/2,570 ms**. Its busy-window rate estimate was **$0.0401 per 1,000** versus **$0.0684** for always-on three-epoch Qwen. Those estimates use published resource rates, observed worker counts, and pass durations; they are not billed costs. Each path was a separate warm session on a balanced research sample, so these figures are not production traffic forecasts.

Qwen was a **shadow** comparison at the endpoint: the deployed alert still came from MiniLM. We tested optimized Qwen serving in repeated starts, but the proposed router changed borderline dev decisions or exceeded its predeclared false-alert budget. We kept the D-028 active policy while the Qwen router remained unverified. Five initial cold attempts completed no full five-path round; a later retry completed one round before a gateway preemption interrupted the second. The planned three-round comparison remains incomplete. The [full timing record](../week10/DEPLOYED_MEASUREMENT.md) keeps those failures visible.

## What we take from it

The formal three-seed result still answers the question we committed to first: the hardened encoder improved on the earlier baseline, and unfamiliar attacks exposed real gaps. The later, separately frozen pass adds a strong finding: a larger encoder helped further, while the fine-tuned Qwen shortlist pipeline caught the most changed names **on this audited benchmark**. Flooding remained difficult even for Qwen: 54.3% recall after one epoch.

Other public work studies related problems. [OpenSanctions Pairs](https://arxiv.org/html/2603.11051v2) supplies a much larger expert-labeled set for sanctions and OSINT entity matching. A [Federal Reserve staff study](https://www.federalreserve.gov/econres/feds/files/2025092pap.pdf) has already explored LLM screening cascades. Atlas's contribution is the recorded stress test of deliberate name changes and the measured failures and tradeoffs of these particular pipelines. We are not claiming the first sanctions benchmark or a new cascade architecture.

The fixed top five contains the target name or strong alias for **96.7% of attacked dev queries** (95% entity-cluster interval **96.0–97.3%**). That is a retrieval ceiling, not a router score. On a separate 2,000-pair OpenSanctions sample, the three-epoch Qwen judge ranked raw upstream labels more consistently than MiniLM for both people and organizations; the [exploratory report](../week9/EXPLORATORY_RESULTS.md) gives the numbers and source checks. Those labels have unresolved disagreements with our owner review, and no independent identity adjudicator was available. That pair study cannot establish a whole-list screening false-alert rate or resolve which labels are right. Stronger validation needs independently adjudicated examples.

The [dataset description](../DATASHEET.md), [original test analysis](../GATES.md), [supplemental analysis](SUPPLEMENTAL_CHALLENGERS.md), [serving report](../week10/DEPLOYED_MEASUREMENT.md), and [code and reproduction guide](../CHALLENGER_REPRODUCE.md) contain the exact panels, hashes, per-attack values, and limitations. The [weights and dataset release package](../week12/RELEASE_PACKAGE.md) is still being prepared, so this draft should remain unpublished until the referenced artifacts are available and checked.

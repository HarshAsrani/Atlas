# Day 20: baseline 3, the OpenAI API judge (`gpt-6-luna`): trial record

Status: **done on dev.** The 200-pair trial found that the API does not return the scores the
D-015 rule needs; the owner chose vote share over k = 5 samples (D-022, option 1 below) and the
full runs and sanity controls followed. The trial sections describe the first design (logprobs);
the code now uses `n=5` samples and `max_completion_tokens: 32` (`atlas/api_judge.py`). What
happened next: [DAY21_GATE2.md](DAY21_GATE2.md). Reproduce: [../REPRODUCE.md](../REPRODUCE.md).

## Model and settings

| Item | Value |
|---|---|
| Model id | `gpt-6-luna`, listed by `GET /v1/models` on 2026-10-26. No dated snapshot is listed; the served model in every response is `gpt-6-luna`. |
| Prompt | `atlas.judge.messages` (frozen, the same as the local judge) |
| Reasoning | `reasoning_effort: none` (the lowest value the model accepts; owner: "okay for now") |
| Logprobs | `logprobs: true`, `top_logprobs: 5` (the API maximum) |
| Output cap | `max_completion_tokens: 8` (a cap of 1 is rejected: "output limit reached") |
| Temperature | not sent: the model accepts only the default (1). Temperature does not change the logprobs of a one-token answer. |
| Pricing | $0.10 in / $0.50 out per 1M tokens, third-party listing, confirmed by the owner. The proxy blocks openai.com, so it is not checked against OpenAI's page. |

## Trial: 200 candidate pairs (first 40 dev queries, clean recall, shortlist k = 5)

Command: `python scripts/score_api_judge.py --tag dev --limit 200 --fresh` (key supplied via the local environment)

| Item | Value |
|---|---|
| Calls | 200, no errors, no retries needed |
| Tokens | 25,223 in, 800 out (about 126 in and 4 out per pair) |
| Cost | $0.0029 (estimate, at the list price) |
| Answers | Yes 77, No 123 |
| Pairs with a log-odds score | **17 of 200.** The other 183 list only the answer token itself in `top_logprobs`. |

Hard answers against the dev recall labels (label 1 = the candidate is the query's listed target):

| | Answer Yes | Answer No |
|---|---|---|
| Target (40 pairs) | 40 | 0 |
| Not the target (160 pairs) | 37 | 123 |

This is 40 queries, not a metric. It is a false-positive rate of 23% on the shortlist, and recall
on 40 targets, so it says nothing about recall at 1% FPR.

## What the API returns

- The answer token's `logprob` is 0.0 or about -1e-4 (a near-certain answer).
- `top_logprobs` lists only the sampled token in 183 of 200 pairs. The alternative (the other
  Yes/No token) is missing, so the log-odds of D-015 (`log-sum-exp(Yes variants) -
  log-sum-exp(No variants)`) cannot be formed for those pairs.
- The 17 pairs that do list both sides give scores, but they are a biased subset, so the scores
  file is not written (a partial file would drop queries from `report_baselines.py`).
- Imputing a value for a missing side would invent a score, so `atlas.api_judge.api_score`
  returns `None` for it.

## Options that were put to the owner (D-015 item 6 and Task 1, step 3); option 1 was chosen (D-022)

1. **Vote share over k samples** at the default temperature (k = 5 start, about 5x the cost; a
   D-008 note, because it changes how the judge is scored). This gives k + 1 distinct values.
2. **Hard label only**: report the API judge at its single operating point (TPR and FPR), next to
   the curves of the other systems, not on them (D-015 item 6). The trial above is already this
   kind of point, on 40 queries.
3. **Verbalised confidence**, labelled "ordinal, uncalibrated", with the D-015 item 6 checks
   (at least 10 distinct values, rewording rank correlation of at least 0.8, AUROC above 0.5).

Option 1 was chosen, the full run cost about $0.5 at the list price.

## Full dev results (vote share, k = 5; `scripts/report_baselines.py --tag dev`, 2026-10-27)

| system | clean recall at 1% FPR | attacked pooled recall | threshold | negatives tied at it | attacked recall, ties split at random |
|---|---|---|---|---|---|
| jw | 81.1 | 22.5 | 0.95 | 3 | 22.9 |
| jw_norm | 81.1 | 33.9 | 0.95 | 3 | 34.3 |
| encoder | 84.4 | 41.8 | 0.87 | 1 | 41.8 |
| encoder_norm | 84.4 | 52.6 | 0.87 | 1 | 52.6 |
| qwen35_2b (zero-shot, local) | 28.2 | 22.4 | 1.75 | 16 | 23.4 |
| **gpt6_luna (vote share)** | **0.0 (0.0-0.0)** | **0.0 (0.0-0.0)** | **1.00** | **401** | **6.8** |
| gpt6_luna_norm | 0.0 (0.0-0.0) | 0.0 (0.0-0.0) | 1.00 | 401 | 6.8 |

Intervals are 95% cluster bootstrap (resampling entities). Tie counts: 401 negatives sit at the threshold; the randomized-tie figure is attacked recall only (the report does not give a randomized clean figure).

Normalize ablation for gpt6_luna (attacked pooled recall, on minus off, paired 95% CI): +0.0 (+0.0 to +0.0).

Score distribution (share of 5 samples answering Yes):

| query kind | 0.0 | 0.2 | 0.4 | 0.6 | 0.8 | 1.0 |
|---|---|---|---|---|---|---|
| clean positives (700) | 3 | 0 | 0 | 0 | 0 | 697 |
| attacked positives (6,897) | 230 | 47 | 39 | 41 | 94 | 6,446 |
| negatives (3,000) | 2,018 | 207 | 121 | 110 | 140 | 404 |

**Reading.** The judge answers Yes to almost every clean positive, and to all five samples for
13.5% of negatives. At a 1% FPR the threshold has to sit at 1.0, where 401 negatives tie. Strict
recall is therefore 0 on clean and attacked queries. The 6.8% randomized-tie figure is a tie
artefact, not a detection rate. This is the D-015 item 1 limit (ties at the extremes) in its
extreme form. It is a finding about this prompt and this model, not a scoring error: the
distribution above is the model's own output.

Normalization does nothing for the API judge (the normalized and raw runs give the same
recall, and the normalize ablation is 0 on both): the judge already reads the attacked forms as
matches. The local Qwen judge was the other way round (normalize -2.0 points).

**Vote-share limits (D-022).** Six values, heavy ties, and the threshold lands on the tie.
Reporting the operating point (TPR and FPR at the strict rule, 0% at 1% FPR) is the honest
summary; the curves are not meaningful for this scorer. A log-odds scorer, which the API would
not return (see above), or a prompt change would be needed for a ranking, and a prompt change is
a new frozen prompt that needs its own decision (no tuning on dev, D-021).

## Sanity controls (`scripts/judge_sanity.py`, dev only, k = 5, 600 calls, about 0.01 USD at the list price)

| control | n | 5/5 Yes | at least one Yes | mean Yes votes |
|---|---|---|---|---|
| identical name, same name on both sides | 100 | 100.0% | 100.0% | 5.00 |
| unrelated: different entities, no shared word | 100 | 0.0% | 0.0% | 0.00 |
| swap, original roles (real recall pairs) | 200 | 90.5% | 93.5% | 4.62 |
| swap, reversed roles | 200 | 92.0% | 95.0% | 4.66 |

The pipeline responds to its input: identical names are Yes and unrelated names are No. The
13% Yes rate on panel negatives therefore does not come from a broken pipeline. It comes from
panel negatives that share words with their candidate. Role swap barely changes the answers.

Blinded audit sheet for the 30 of 404 5/5-Yes negatives: `data/audit/dev_audit_blind.csv`.
The key (kind and score) is kept outside the repo until the owner has labelled it.

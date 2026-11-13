# Week 8 decision brief

**2026-11-05.** The Phase 2 changes are committed at `aeaa295`; the owner says the model weights have been preserved. The owner selected a **provisional first-measurement** router in D-038 after this saved-dev sweep. This brief does not claim held-out router performance or reopen either test pass.

## 1. Complete the comparison protocol

**First-measurement objective chosen:** the 30% band is the starting point for a balanced recall/usage measurement (D-038). The fixed benchmark operating point remains recall at 1% FPR on the corrected-high dev panel. Before any new sealed data is scored, lock the final router selection rule after measuring latency and cost; for example, highest attacked recall within an explicit judge-traffic and latency budget. The 0.1%, 1%, and 5% prevalence calculations are illustrations, not estimates of real traffic. The same-shortlist OpenSanctions name-only dev check is complete: score ties prevent a nonzero-alert point at or below 1% FPR; see [the local report](../../data/results/dev_phase3_ofac_shortlist.json). The BF16 and float32-head vLLM serving cutoffs both failed their later three-start repeat gates; see [the run record](LIVE_LATENCY.md). No optimized router policy is selected.

The saved D-028 top-five shortlist is byte-identical between the one- and three-epoch Qwen dev runs. Their D-028 full-list score files also match the original byte-for-byte. The zero-shot Qwen dev control uses the same shortlist. This supports a matched dev comparison without another model run.

**Prior-work matcher feasibility:** [OpenSanctions' open-source `nomenklatura`](https://github.com/opensanctions/nomenklatura) at inspected Git revision `a9138bb9c1300c38efbbef326555099e301b561a` contains `ofac_name_score`, a local name-pair scorer, and `OFACMatcher`, which adds non-name qualifiers. The name-pair scorer can now be tried on D-028's fixed shortlist as a **same-shortlist judge baseline**. That would not be a whole-list OpenSanctions screening comparison: its matcher does not supply Atlas's candidate retrieval. The hosted API and changing OpenSanctions database would change the task. Keep the existing full-list Jaro-Winkler and token-set baselines either way.

**Fixture status:** The [local report](../../data/results/phase3_ofac_fixture.json) passes the pinned upstream public CSV check: 157/164 positive pairs within five points, mean absolute delta 1.49 points, and 5/6 negatives below 0.8. The script rejects an installed scorer or fixture CSV that differs from the inspected `4.17.4`/`a9138bb9` source. An isolated `/tmp` Conda environment supplied prebuilt `PyICU`; no Homebrew change was needed. This validates the upstream implementation before the separate Atlas dev comparison below.

**Same-shortlist dev result:** The [local score report](../../data/results/dev_phase3_ofac_shortlist.json) applies that pinned OFAC-style **name-only** formula to all 52,985 saved D-028 dev candidate pairs without changing retrieval. On the 2,933 corrected-high dev negatives, **78 tie at its maximum score of 1.0**. The strict `>` threshold needed to stay at or below 1% FPR is therefore 1.0 and yields zero alerts. Alerting at score 1.0 instead gives **38.7% attacked recall at 2.66% FPR** (78 panel false alerts), with 77.1% clean recall. This is a dev diagnostic of a score-resolution limit, not a held-out or full-list OpenSanctions comparison. It omits OpenSanctions' candidate retrieval, non-name mismatch qualifiers, and current [`logic-v2` matcher](https://www.opensanctions.org/docs/api/tuning/); it does **not** establish how their full screening system compares with Atlas. A stronger prior-work comparison remains open. No test rows were scored.

## 2. Choose and build one router

**First-measurement decision (D-038):** the owner chose the 30% band and explicit `unresolved`/manual-review behavior if Qwen is unavailable. D-028 seed 0 retrieves the shortlist; the three-epoch adapter is used for this first routed path because it led on saved dev. The one-epoch adapter remains a comparator. Log IDs, score, route, model version, and timing for experiments; avoid logging raw user-entered names in a public demo.

The new [saved-dev sweep](../../data/results/dev_phase3_router_sweep.json) evaluates D-028 seed 0 with either Qwen adapter. These are **fitted development point estimates**, not an independent gain or deployed latency measurement:

| Policy on D-028 top five | Attacked recall, Qwen 1 epoch | Attacked recall, Qwen 3 epochs | Judge share at illustrative 1% prevalence |
|---|---:|---:|---:|
| D-028 only | 70.4% | 70.4% | 0% |
| 20% class-balanced uncertainty band | 82.1% | 82.1% | 8.1% |
| 30% band | 84.5% | 85.0% | 14.7% |
| Judge every query | 86.9% | 88.8% | 100% |

Every row is calibrated to at most 1% FPR on **the same dev negatives** used to fit it. The 30% band was the first latency target, and 20% remains a lower-usage alternative if a later policy decision needs it. The [live dev measurement](LIVE_LATENCY.md) is now available; a final policy and budget have not been locked for independent validation. Qwen's three-epoch dev edge did **not** persist on the supplemental test panel, so retain both adapters as comparators rather than choosing from that test result. The [selected dev trace](../../data/results/dev_phase3_router_trace.csv) and [manifest](../../data/results/dev_phase3_router_trace_manifest.json) record every local route without raw names. Their scores are a replay; the live measurement is separate.

## 3. Run a matched ablation without losing the challenger story

**Decision needed:** the reporting contract, not a new model winner. Show every available method in each relevant view:

| View | Systems to retain | Boundary |
|---|---|---|
| Development accuracy and per-attack failures | D-028 three seeds; mmBERT three seeds; zero-shot Qwen; one- and three-epoch Qwen on D-028 top five; routed D-028 + one chosen judge | Same corrected-high dev panel. Separate full-list encoders from shortlist-plus-judge pipelines. Dev-fitted router metrics are optimistic. |
| Held-out results already frozen | Original formal D-028 three-seed Gate 3; separately frozen supplemental D-028 seed 0, mmBERT three seeds, and both Qwen pipelines | Preserve the two corrected panels, confidence intervals, and protocol labels. Do not score a new system on either test set. |
| Warm-path latency, cold start, and cost | D-028 full-list; mmBERT full-list; D-028 + Qwen one epoch; D-028 + Qwen three epochs; selected router | Same hardware, software, input mix, candidate count, and timing method. Report candidate generation and judging separately and together. No cost claim from judge-share counts alone. |
| Public-data transfer, if locked and accessible | All feasible frozen encoders and Qwen judges, with name-only pair inputs | A pairwise transfer check is a different task from whole-list screening. State exclusions, source overlap, and license. |

The [dev-only replay script](../../scripts/phase3_dev_router.py) writes the [score and policy sweep](../../data/results/dev_phase3_router_sweep.json) from saved CSVs, records input hashes, checks panel alignment and FPR, and refuses to overwrite its result. It runs no model or API. The direct dev system scores include 70.4% attacked recall for D-028 seed 0; 77.3–78.8% across mmBERT seeds; 86.9% for Qwen one epoch; and 88.8% for Qwen three epochs. These are decision inputs, not new held-out findings.

## 4. Make the OSS decision at Day 56

**Decision needed:** is there a reproducible issue in serving, model loading, or matcher integration that can be fixed upstream with a focused test and maintainer-compatible change? If yes, select one issue and make the PR. If the investigation finds no useful upstream fix, publish the reproduction and the reason for stopping; the plan explicitly accepts a documented investigation. The router and evaluation work take priority over creating a PR solely to tick a box.

The concrete Qwen3.5 LoRA attachment bug from Atlas's [serving smoke](../week4/SERVING_SMOKE.md) is **already fixed upstream** by [vLLM PR #62224](https://github.com/vllm-project/vllm/pull/62224); [issue #49354](https://github.com/vllm-project/vllm/issues/49354) is closed. It is a good engineering finding and reproducible investigation, but not a new PR opportunity. Before a Day 56 decision, check whether a released vLLM version includes that fix and whether any new, narrow problem emerges from the matched serving benchmark. If nothing does, document the investigation instead of duplicating the upstream change.

## Immediate order

1. The OpenSanctions name-only public fixture and same-shortlist dev baseline are complete. Report its 1.0-score tie limit and the reachable 2.66%-FPR operating point; keep it separate from whole-list OpenSanctions screening claims.
2. Review the [completed live dev timing](LIVE_LATENCY.md), including Qwen score drift and the missing independent service cold-start measurement, before locking a final router objective. The live policy sits outside the frozen `src/atlas` tree.
3. After the owner accepts OpenSanctions Pairs access terms, lock its public-data slice and overlap exclusions before external scoring. Keep all existing Gate 3 and supplemental outputs closed.

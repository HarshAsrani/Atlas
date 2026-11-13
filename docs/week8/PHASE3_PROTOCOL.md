# Phase 3 evaluation protocol — working specification

**Status (2026-11-05):** direction approved under D-036; the owner chose a public dataset for external validation. [Candidate assessment](PUBLIC_DATASET_ASSESSMENT.md) selects OpenSanctions Pairs as the primary expert-labeled pairwise candidate and Tamga as a narrower diagnostic. D-038 selected a provisional 30% D-028/Qwen-three-epoch band with an unresolved fallback; its [first live timing run](LIVE_LATENCY.md) is complete. The precise external slice and final router policy remain open. This document is not a locked confirmatory protocol yet. Record remaining choices and hashes before any independent evaluation outputs are inspected. The original Gate 3 and D-033 supplemental test passes are closed.

## Question and comparison

The [Week 8 decision brief](DECISION_BRIEF.md) records the local matcher feasibility check, the saved-dev router sweep, and the choices still needed before policy lock.

How much of the remaining attacked-name recall can a judge recover from a fixed D-028 encoder shortlist, and what does that recovery cost in false alerts, latency, and dollars? Keep candidate generation, text normalization, list contents, hardware, and input order common across the systems being compared.

| System | Role | Existing evidence |
|---|---|---|
| D-028 `f0w25_norm` | Whole-list encoder reference | Frozen dev and test scores |
| Qwen zero-shot on D-028 top five | Same-shortlist control | Saved dev scores in `data/results/qwen_d028_1epoch/` |
| Qwen one- and three-epoch LoRA on D-028 top five | Judge comparators | Saved dev scores and D-033 supplemental scores |
| One encoder-to-judge router | Gate 4 system | Build and choose band/threshold on dev; no test-based selection |
| Jaro-Winkler and token-set | Simple name-matching baselines | Saved scores; name the screening-list and normalization rules |

mmBERT remains a prominent **whole-list encoder** comparator in every relevant accuracy, error, and measured cost view. Report the one- and three-epoch Qwen **shortlist-plus-judge pipelines** alongside it and D-028 on matched panels, while keeping their architectures clear. A cross-paper score comparison is invalid when the list, labels, prevalence, or operating point differ. The first prior-work candidate is OpenSanctions' [name-only `ofac` matcher](https://www.opensanctions.org/docs/api/tuning/). Its local pairwise implementation is present in `nomenklatura` (see the decision brief), and the pinned [public fixture](../../data/results/phase3_ofac_fixture.json) passed locally. The next step is a same-shortlist Atlas dev comparison. That would be a matched judge baseline, not a whole-list screening score. Retain Jaro-Winkler and token-set as full-list baselines and record the prior-work decision before any new sealed evaluation.

## First check: shortlist coverage

Run `python scripts/phase3_shortlist_coverage.py` from the repository root. It reads the saved, byte-identical D-028 dev top-five files from the one- and three-epoch Qwen runs, the dev positive rows, and the original OFAC XML. A hit means at least one of the top *k* candidate strings is the target entity's primary name or strong alias. It excludes collision rows and reports clean, pooled attacked, and per-attack coverage for *k* = 1, 3, 5. The script checks shortlist completeness and hashes its inputs; it neither calls a model nor reads test data.

The saved [result](../../data/results/dev_d028_top5_coverage.json) has 699 clean and 6,885 attacked noncollision dev queries from 605 entities. Top-five coverage is **99.6% clean** (95% entity-cluster CI 99.0–100.0) and **96.7% attacked** (96.0–97.3); middle-name truncation is lowest at **86.7%** (83.5–89.7). These are name-string retrieval ceilings. They do not include a judge decision, a false-positive threshold, or ambiguity resolution when one string names several entities.

## Router and measurements

1. Use the D-028 shortlist and saved matched dev judge scores. Reuse the zero-shot control already scored on that shortlist; do not rerun it merely to fill a table.
2. D-038 picks the 30% dev band and three-epoch Qwen adapter for the first measurement. The [selected trace](../../data/results/dev_phase3_router_trace.csv) and [manifest](../../data/results/dev_phase3_router_trace_manifest.json) record the fitted threshold, hashes, and explicit unresolved path. Measure latency and cost before keeping or changing the band. Record any final choice and code revision before evaluating it on new sealed data; dev metrics remain fitted and optimistic.
3. Compare encoder-only, judge-on-every-shortlisted-query, and routed operation on the same inputs. Report clean and attacked recall, panel FPR and false alerts per 10,000 benchmark negatives, judge share, candidate-pair evaluations, and per-attack results with entity-cluster intervals where supported. Keep all three D-028 seeds, all three mmBERT seeds, zero-shot Qwen, and both SFT adapters in the matched accuracy view. Show mmBERT separately as a whole-list encoder when comparing system paths.
4. Benchmark D-028 full-list, mmBERT full-list, D-028 plus each Qwen adapter, and the chosen router on the same specified hardware and software versions. Measure end-to-end routed p50 and p99 directly; report cold start separately. Derive cost per 1,000 from measured throughput and a dated rate, including the judge share. Use 0.1%, 1%, and 5% prevalence only as illustrative reweighting scenarios, not customer forecasts.

The new live implementation is `scripts/phase3_live_inference.py`; one owner-approved `modal run scripts/modal_phase3_latency.py` L4 measurement completed on 2026-11-05. It selected 100 collision-free, corrected-high dev rows of each kind by SHA-256 of row ID, measured 300 warm serial requests per path, and compared live score samples with the saved dev scores. It recorded model/list setup separately, judge share, pair requests, hardware, dependency versions, hashes, and a dated rate-based cost estimate. It uploaded the OFAC XML, three dev pair CSVs, dev audit labels, four saved checkpoint/adapter directories, pinned Qwen reference, and the new inference scripts; no test files were uploaded. The [measurement report](LIVE_LATENCY.md) and [per-request JSON](../../data/results/phase3_live_latency.json) are the record. A serial research benchmark is not a production concurrency, independent cold-start, or network-latency measurement.

D-039 makes the BF16-head vLLM score a separate prospective serving variant. The [full-dev score report](../../data/results/phase3_vllm_bf16_full_dev.json) and [corrected-high calibration](../../data/results/dev_phase3_router_bf16_calibration.json) retain D-038's encoder threshold and 30% band radius and fit only the judge cutoff on dev negatives. The BF16-specific trace is saved separately. The subsequent [three-start repeat gate](../../data/results/phase3_bf16_repeat_report.json) failed its fixed zero-decision-flip rule, so BF16 is **not** a selected deployment policy. The owner separately approved the D-040 full-dev float32-head fallback; it was submitted as call `fc-01M6RN4PDDW8ERV07EVJCQ8WM0` and its comparison is pending. No old test result was used for these serving checks.

## Independent validation decision

The owner chose a public dataset. The [assessment](PUBLIC_DATASET_ASSESSMENT.md) documents why OpenSanctions Pairs is the primary expert-labeled **pairwise** candidate and why Tamga requires extensive OFAC-overlap exclusions. Access, revision, final slice, and overlap audit remain to be fixed before scoring. Pairwise transfer is not an end-to-end list-screening result.

The [Week 9 transfer protocol](../week9/PUBLIC_TRANSFER_PROTOCOL.md) now specifies the name-only task, prospective exclusions, sample/metric rule, and release boundary. The reproducible [Tamga exact-overlap audit](../../data/results/phase3_tamga_overlap.json) leaves 1,234 positives and 2,534 negatives; fuzzy/entity overlap remains open. OpenSanctions Pairs access and its source overlap check are still pending, so the external evaluation is not locked.

Before a new data source is used, record its license, snapshot, sampling frame, entity overlap with all Atlas splits, what counts as a true match, how hard nonmatches were found, who adjudicated uncertain labels, and the output manifest. Keep it separate from the OFAC-derived benchmark. A claim at 1% FPR requires enough independently adjudicated negatives to resolve that operating point; target at least 3,000. Otherwise report the observed error counts and uncertainty without a 1%-FPR headline. Predeclare model list, thresholds, sample size, exclusions, and analysis before seeing scores. This check will still not represent real customer traffic unless its sampling frame actually does.

## Stop rule and release

By Gate 4, if a matched router comparison and credible independent sample are unavailable, publish the frozen Gate 3 and supplemental results with the dev-only router clearly labeled exploratory. Release the attack generator, split and label-audit protocol, fixed score outputs, manifests, code revision, and exact checkpoint hashes or artifacts. Document the unrecoverable historical dev scorer versions and Qwen training-base revision; do not claim clean-clone inference reproduction until weights are archived. No additional scoring or tuning on the old test set is part of Phase 3.

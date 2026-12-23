# Atlas: an audited stress test for multilingual name matching

## Abstract

Atlas asks how name-screening systems behave when a listed name is changed in plausible but adversarial ways. The project builds deterministic perturbations from an OFAC sanctions-list snapshot, separates entities across training and evaluation, audits a hard-negative panel, and compares string matchers, multilingual encoders, and a fine-tuned language-model judge. It also measures a research endpoint under matched warm workloads. The formal three-seed hardened encoder obtained 68.4% mean attacked recall at a 1% benchmark false-positive rate. A later, separately audited pass found 76.9% mean recall for mmBERT and 86.5% and 86.3% for two Qwen shortlist pipelines. These results are controlled benchmark observations, not estimates of screening accuracy on real customers. The project is not an identity-verification or compliance system.

## 1. Problem and design choices

Name screening must handle aliases, transliteration, reordering, abbreviation, and other changes while limiting false alerts. Name similarity alone cannot establish identity: different people can share names, and the same entity can have many names. The operating point also matters. A system that catches more matches by alerting on a large fraction of nonmatches may be unusable in practice.

Atlas separates three questions. First, can a full-list retriever find a relevant candidate? Second, can a scorer distinguish generated matches from hard negatives at a fixed benchmark false-positive rate? Third, what serving cost and delay does a complete pipeline incur? A model that scores a fixed shortlist depends on the retriever: it cannot judge a true name that never reaches it. Likewise, a favorable development-set router replay is not evidence of a stable deployed policy.

The project deliberately chose an auditable stress test over a claim of complete sanctions coverage. It used one public source for the main benchmark, generated changes with fixed seeds, locked system choices before held-out scoring, and kept later exploratory studies distinct. This made failure modes inspectable, but also limited external validity.

## 2. Data, attacks, and negative-panel audit

The main benchmark starts from the 2026-10-15 US Treasury OFAC enhanced SDN snapshot. Atlas reads primary names and strong aliases, including native-script names; weak aliases are tracked separately. The snapshot contains 17,556 person and organization seeds. Entities sharing normalized names or aliases are grouped before a deterministic 70/15/15 train/dev/test split, reducing leakage from related names across partitions. The source file and split hashes are recorded in [REPRODUCE.md](REPRODUCE.md).

The full development and test sets each contain 700 generated positive query pairs and a 3,000-name negative panel before collision exclusions. Negatives include difficult shared-name and organization-form cases as well as recombinations of source tokens. They are not a random sample of real customers. Applying 12 perturbations creates attacked examples, including homoglyph and zero-width changes, Unicode normalization, phonetic changes, transliteration collapse, reordering, abbreviation, middle truncation, legal-suffix changes, flooding, and inversion. Some perturbations are not applicable to every seed. Flooding, homoglyphs, and phonetic changes were held out of encoder training to test generalization to attack types not used by that training recipe.

A negative assembled from different records can still plausibly identify the same entity. Atlas therefore pooled high-scoring candidate negatives for blind review. In the original test audit, the owner accepted 48 same-entity labels among 447 reviewed rows; the corrected-high panel retained 2,951 noncollision negatives. The later challenger pass added ten reviewed candidates, four accepted as same-entity, leaving 2,947 negatives. These owner-accepted labels sometimes used model draft suggestions and were not independently adjudicated by multiple reviewers. Of 553 development-panel labels, 363 were originally recorded as unreviewed model drafts. On 2026-12-22 the owner confirmed having reviewed and accepted all 553 labels and reasons; the original `source` fields preserve their historical provenance. The review date and method were not recorded. The separate `dev_panel_labels_owner_confirmed.csv` records the later confirmation without changing the frozen labels. The original and supplemental corrected panels must not be silently combined.

## 3. Measurement and baseline decision

Systems are evaluated by attacked recall at a threshold allowing at most 1% false positives on the specified negative panel. The threshold uses a strict `>` rule, including tied scores; a coarse scorer may not have a usable 1% operating point. Related queries share an originating entity, so reported confidence intervals use entity-cluster bootstrap resampling rather than treating every perturbed pair as independent. Per-attack results are descriptive, not separate selection gates. Thresholds are benchmark operating points, not ready-to-deploy cutoffs.

On corrected development data, the normalized baseline encoder reached 54.7% attacked recall at 1% FPR, while the strongest zero-shot Qwen judge variant reached 24.7%. The preregistered decision therefore selected the encoder-hardening path (Case B), rather than making a zero-shot LLM judge the main system. An API judge's coarse vote-share scores did not provide a valid 1% FPR point; its higher-FPR result cannot be presented as comparable at 1%.

The final D-028 recipe used the multilingual MiniLM encoder, hard negatives mined by an earlier encoder, 3× sampling for four weak trained attacks, and a second perturbation on 30% of attacked training names. Three seeds used two epochs, batch size 32, learning rate 2e-5, and maximum length 48. At screening time, normalized embedding cosine similarity is fused with a normalized token-set score at weight 0.25; the full list of primary names and strong aliases is searched. The recipe and three seeds were fixed before the original test pass.

## 4. Frozen and supplemental test findings

On the original corrected-high test panel, the hardened encoder averaged **68.4% attacked recall**, with a 1.1-point seed standard deviation and a 67.6–69.6% range. Mean clean recall was 93.5%. The earlier normalized encoder reached 57.6% attacked recall on the same panel; the mean gain was 10.8 points. The three encoder-held-out attack types pooled to 44.9% recall, compared with 76.0% for the other attacks. Flooding was particularly difficult: D-028 averaged 15.4% recall on that attack. These are generated, noncollision test queries, not real-traffic failure rates. The [original summary](data/results/test_final_summary.json) and [input manifest](data/results/test_run_manifest.json) preserve the formal result.

After the formal result, Atlas explored a larger fully fine-tuned mmBERT encoder and Qwen3.5-2B LoRA judges. A separate, authorized supplemental pass fixed three five-epoch mmBERT seeds and both one- and three-epoch Qwen adapters. Each Qwen pipeline scores the same D-028 seed-0 top-five candidate list and takes its best judge margin. The judge compares the first-token `Yes` and `No` logits; its margin is not a calibrated match probability.

| System | Attacked recall at 1% panel FPR | Evaluation |
|---|---:|---|
| D-028, three-seed mean | 68.4% | Original 2,951-negative corrected-high panel |
| mmBERT, three-seed mean | 76.9% | Separate 2,947-negative supplemental panel |
| Qwen one epoch, D-028 top five | 86.5% | Separate supplemental panel |
| Qwen three epochs, D-028 top five | 86.3% | Separate supplemental panel |

The mmBERT seed range was 76.0–77.8%. The Qwen three-minus-one difference was −0.1 points, with a paired 95% entity-cluster interval from −2.2 to +2.2 points. The test did not establish that longer fine-tuning helped. There was no same-shortlist zero-shot Qwen control in the supplemental test, so the result does not isolate the causal contribution of fine-tuning. Neither the stronger challenger scores nor their expanded audit change the original formal result. See the [supplemental report](data/results/supplemental_challengers/test_report.json) and [audit lock](data/results/supplemental_challengers/audit_lock_manifest.json).

## 5. Retrieval, routing, and remaining weaknesses

The saved development top five contained the target primary name or strong alias for 96.7% of attacked and 99.6% of clean noncollision queries. That measures candidate coverage, not end-to-end recall. A development-fitted band around the D-028 threshold sent uncertain queries to the three-epoch Qwen judge; replaying saved scores produced about 85.0% attacked recall for a 30% band, with an illustrative judge share dependent on the assumed prevalence. Those are fitted development results, not a held-out router validation. The underlying coverage and router records are [here](data/results/dev_d028_top5_coverage.json) and [here](data/results/dev_phase3_router_sweep.json).

The failure breakdown separates retrieval and judgment. Among 699 development flooding queries, 49 lacked a known target in the top five; another 260 had the target present but the three-epoch Qwen pipeline still did not alert at its development cutoff. Among 517 middle-truncation queries, the corresponding counts were 69 and 130. A different shortlisted candidate can cause an alert, so these counts do not prove a single cause for each miss. Any improvement suggested by these diagnostics needs new sealed evaluation data rather than repeated selection on the same examples. See the [saved failure analysis](data/results/dev_phase3_attack_failures.json).

## 6. External pair comparison

A separate exploratory OpenSanctions Pairs v1 study evaluated seven scorers on 2,000 selected person and organization name pairs, using raw upstream labels. It measured pair ranking directly, not full-list retrieval, a 1%-FPR threshold, or deployment accuracy. The three-epoch Qwen judge achieved AUROC 0.867 on person pairs and 0.924 on organization pairs; D-028 seed 0 achieved 0.726 and 0.844. The person and organization mixtures were deliberately selected, and source cohorts overlap. The [aggregate report](data/results/phase3_opensanctions_exploratory_report.json) records the methods and intervals.

A separate 300-row owner review, contained in the unscored reserve rather than the scored 2,000, had 34 disagreements with upstream labels and many name-only ambiguities. There was no independent second reviewer. The review therefore limits interpretation of the raw-label ranking result but does not measure errors on the scored rows. Another 6,000 pairs remain unscored. A stronger identity-generalization claim needs independent adjudication, overlap resolution, and a fresh preregistered protocol; the gated rows and review materials are not part of the release candidate.

## 7. Serving study and deployment decision

Optimized vLLM BF16 and float32-head variants failed predeclared multi-start decision gates. Accelerated Transformers gave identical scores across three starts, but changed seven decisions relative to the original router trace and exceeded the fixed development false-alert budget by one case. Atlas consequently kept D-028 as the only active `alert`/`clear` policy and exposed Qwen results as shadow comparisons. A shadow failure does not change the active decision.

The proxy-authenticated research endpoint ran five paths on the same 300 balanced development names at serial and 1/4/8/16-client levels. Each of 25 passes completed 300/300 requests with zero errors; D-028's active preflight had zero decision flips. At 16 clients:

| Warm path | Client p50 / p99 | Completed/s | Busy-window estimate / 1,000 |
|---|---:|---:|---:|
| D-028 active | 823 / 1,516 ms | 11.35 | $0.0263 |
| mmBERT score only | 970 / 1,746 ms | 9.43 | $0.0317 |
| Qwen one epoch, always-on shadow | 1,235 / 2,225 ms | 7.46 | $0.0781 |
| Qwen three epochs, always-on shadow | 2,087 / 3,872 ms | 4.37 | $0.0684 |
| Qwen three epochs, band shadow | 1,280 / 2,570 ms | 7.46 | $0.0401 |

The band invoked Qwen for 76/300 requests in this balanced cohort. Paths were measured in separate warm sessions; the costs are resource-rate estimates over observed busy windows, not invoices or production forecasts. The [saved endpoint reports](data/results/phase3_endpoint_load.json) and separate Qwen reports contain the full measurements.

Cold starts were tested separately. Initial attempts faced L4 capacity delays and timeouts. A December 20 retry completed one five-path round before a gateway preemption interrupted round two; one second-round setup duration also exceeded the client's elapsed time. A December 22 retry returned four responses before a client read error. A later attempt was interrupted before recording requests. There is no complete three-round comparison, and these observations do not establish a production cold-start distribution or SLA. The [December 20](data/results/phase3_endpoint_cold_20261220.json) and [December 22](data/results/phase3_endpoint_cold_20261222.json) records preserve the partial attempts.

## 8. Provenance, release, and further work

Code and documentation are Apache-2.0; Atlas-generated material under the specified data directories is CC BY 4.0 to the extent Atlas holds rights. Treasury source facts and raw files are outside that grant. Atlas model artifacts are offered under Apache-2.0, with upstream license notices retained. A retired OpenSanctions CSV remains in older Git history under CC BY-NC terms, distinct from the main OFAC benchmark. Gated OpenSanctions rows, private review data, proxy credentials, and private score keys are excluded from the proposed release.

The saved scores, hashes, audit records, and model manifests make the reported observations inspectable. Exact historical recreation remains limited: the old Qwen training-base revision and four historical development-source hashes were not recovered, and the model weights are not yet publicly available. The [reproduction guide](REPRODUCE.md) separates artifact verification from inference reproduction. The `codex/research-archive` branch preserves dated reports, decisions, and original workflows.

The most useful next experiments are independent review of a newly locked external evaluation; targeted, fresh-data tests of flooding and truncation; reproducible active-policy decisions across deployments; and complete cold-start measurements with failure handling. The release packages identify the selected benchmark files, source attribution, model licenses, and upstream notices; the restored weights and clean-clone checks support reproduction. These steps support a reproducible research release; they do not convert the benchmark into a validated compliance product.

# Atlas — Phase Gates

Gates are **go / pivot** checkpoints. Gate 2 is **pre-registered**: its rules below are committed before any baseline result exists, and the only allowed change is the power-check adjustment on Day 14 (see below), logged in [DECISIONS.md](DECISIONS.md) (D-008). Every metric uses cluster-bootstrap 95% CIs (resampling seed entities, not pairs). Gate days move only if the end date moves (D-010).

| Gate | Day | Pass criteria | If it fails (pivot) |
|---|---|---|---|
| **1: Setup** | 7 | Modal endpoint serves a 1B model, <2s · Repo skeleton + CI green · OSS target considered (3 candidates) | Items slip; no scope cut |
| **2: Eval + baselines** | 21 | See Gate 2 table below | Case B path, not a failure |
| **3: Model** | 49 | Case A: judge beats the better of {Jaro-Winkler, hardened encoder} on **band examples**, paired CI lower bound > 0, evaluated once on test · selection done on dev only · full-vs-LoRA and label-only / +rationale / shuffled-rationale ablations reported · 3 seeds on the final config · held-out-attack gap reported · GRPO done or dropped (kill Day 40). Case B: hardened encoder reported with the same rigor and the judge reported as a labeled negative-result ablation | Ship eval suite + baselines + best system as the contribution, with a postmortem |
| **4: System + adversarial** | 63 | Three-layer system end to end · decision traces, prediction logs, latency per path (D-001) · top-five retrieval coverage · per-strategy degradation for all 12 attacks, exploratory with CIs · one dev-chosen router compared with encoder-only and judge-on-shortlist under matched candidates and hardware · cost/recall Pareto, alerts per 10,000 at stated illustrative prevalence, and cost per 1K decisions. D-036 adds a separate external-validation track; the original Gate 3 test is closed. | Report the benchmark and failure analysis; keep the router exploratory if matched measurements or independent validation are unavailable |
| **5: Deploy + OSS** | 77 | Public Modal URL live, latency reported per path, cold start separate · OSS contribution: merged, in review, **or** a written investigation with a reproduction (D-010) | Keep it open; the investigation counts |
| **6: Ship** | 84 | Design doc 1,500-2,000 words · 60s video · README headline filled with real numbers · clean-clone reproduction passes | Ship what exists |

**Gate 5 status, 2026-11-14:** The proxy-authenticated Modal endpoint completed the [matched five-path warm load](week10/DEPLOYED_MEASUREMENT.md). Five attempts at the frozen L4 cold-start protocol completed **zero full rounds** after capacity-delayed timeouts or Modal 303 redirects. The [written OSS investigation](week11/OSS_INVESTIGATION.md) is prepared, with further OSS work deferred by the owner. Gate 5 remains open; warm latency does not establish cold readiness.

**Cold retry, 2026-12-20:** One complete five-path round succeeded, but the second stopped at a gateway HTTP 500 coinciding with container preemption; the second-round mmBERT setup duration exceeded client elapsed time, so its independence is unverified. The [report](week10/DEPLOYED_MEASUREMENT.md#cold-retry-2026-12-20) records the limits. The planned three-round comparison and Gate 5 remain open.

**Cold retry, 2026-12-22:** Four paths responded successfully, then the routed-band client encountered a read error before a response; the attempt completed no full round. No corresponding app error or preemption was observed in the recent logs. See the [record](week10/DEPLOYED_MEASUREMENT.md#cold-retry-2026-12-22); the cause is unresolved and Gate 5 remains open.

## Gate 2 (Day 21), pre-registered

**Deliverables**
- Dev and test recall sets (700 pairs each), negatives panels (3,000 names each, incl. hard negatives), 50-pair gold slice labeled by the owner, 12 attacks implemented and unit-tested, datasheet complete, one-command eval.
- Baselines on clean and attacked **dev**: (0) Jaro-Winkler/token-set, (1) fine-tuned encoder, (2) Qwen3.5-2B zero-shot, (3) frontier API (model version and date pinned).

**Metric.** Recall at a fixed 1% false-positive rate, measured on the negatives panel (so the FPR denominator has at least 3,000 names). Differences between systems use a paired cluster bootstrap on the same resamples.

**Primary comparison (the only confirmatory test).** The best judge variant against the better of {Jaro-Winkler, encoder}, pooled over all attacked dev positives. At most 3 judge variants are allowed: 2B zero-shot, frontier API, final SFT.

| Outcome | Rule | What happens |
|---|---|---|
| **Case A** (judge justified) | Difference ≥ 5 points **and** paired CI lower bound > 0 | Weeks 4-7 as planned: SFT judge working the encoder's uncertain band |
| **Case B** (encoder is enough) | CI includes 0 and difference < 3, **or** CI upper bound < 5 | Weeks 4-7 harden the encoder; judge SFT is a time-boxed negative-result ablation |
| **Gray zone** | Anything else | One pre-registered pilot: 500 examples, LoRA, ~3 h, run once, then apply the table again |

**Power check (Day 14).** Simulate the design on the dev prototype. If the smallest detectable effect is above 5 points, the Case A threshold becomes that value (and the Case B 3-point rule scales with it). Log the change in D-008. This is the only permitted change.

**Power check result (Day 14, redone after D-015, 2026-10-23): no change.** Simulated at the planned size (700 positives, 3,000 negatives, recall at 1% FPR, paired cluster bootstrap, 95% interval above 0, 80% power) from the 199-pair dev prototype scored with Jaro-Winkler against the alias-aware list (recall 79.4%). The two string matchers disagree on 11.1% of positives. The smallest detectable gain is **4 points** (3 at half that disagreement; **6 at double**, where power at 5 points is only 78%). The first run, on the primary-names list (recall 35.2%, disagreement 11.6%), gave 4 / 3 / 5 and is superseded by this one. It is not above 5, so Case A stays at 5 points and Case B at 3 points / upper bound 5, as pre-registered (D-008). Read with care: the Case B "difference below 3" band sits under the detectable effect (a true 3-point gain is detected in 60% of studies), so a small real gain can land in it; it is reported as is. If the real encoder and judge disagree on more than about twice as many positives as these two matchers do, the smallest detectable gain exceeds 5 and the D-008 rule will move the Case A threshold: rerun this check with the real systems and with attacked queries before Gate 2 is read. (Day 19 interim, two string systems on attacked dev queries: 4 points at the measured 13.7% disagreement, 3 at half, 6 at double; same conclusion. `docs/week3/DAY19_BASELINES.md`.) (Day 19, real encoder, attacked queries: Jaro-Winkler + normalize vs encoder + normalize disagree on 35.7% and the smallest detectable gain is **6 points**, above 5; a proxy pair, so D-008 is applied on Day 21 with encoder vs the best judge. `docs/week3/DAY19_BASELINES.md`.) Limits: clean queries only (the gate pools attacked queries, whose recall will be lower); a 199-pair pilot; Jaro-Winkler stands in for "the better of {Jaro-Winkler, encoder}", and a stronger encoder changes both recall and disagreement; each simulated pair is its own cluster. Reproduce: `python scripts/power_check.py` (`data/pairs/dev_proto_power.json`).

**Locked on Day 14 (changes need a DECISIONS.md entry):**
- *Recall set (dev, 700 pairs):* 100 per category over the seven positive categories (exact, transliteration, spelling_variant, alias, native_alias, typo, partial; D-013). Collision pairs are held out of headline numbers and reported separately.
- *Negatives panel (dev, 3,000 names):* 15% surname_hard, 10% given_hard, 15% org_form_hard, 30% control_person, 30% control_org; controls recombined from the split's own OFAC tokens (D-014). **Changed by D-023 (2026-10-27):** the gate input is the corrected panel (high-confidence and owner-labelled near-matches removed), with the original and the all-flagged-removed panels reported beside it; the thresholds and the Gate 2 table are unchanged.
- *Data:* `data/splits/split_v1.csv`, seed 0, XML as of 2026-10-15; hashes in each manifest. The test set is built once, the same way, and scored once.
- *Scoring:* a query is screened against the whole list's primary names plus strong aliases and native-script names (D-015; weak aliases out); its score is the best match; every system uses the same list. Baseline 0 is Jaro-Winkler; its token-set variant is added in Week 3. The primary-names-only list is a labelled ablation, not the gate.
- *Power rerun (D-015):* before Gate 2 is read, `scripts/power_check.py` is rerun on attacked dev queries with the real encoder (Week 3, Day 19); if the smallest detectable gain is above 5 points the D-008 rule is applied first.
- *Judge score (D-015):* log-odds of "same entity" at the answer token (logprobs for API models where offered, otherwise vote share over k samples; verbalised confidence only as a labelled last resort, D-015); ties at the threshold are reported with best- and worst-case recall.
- *Pre-declared sensitivity (D-015):* the primary comparison is also reported on spelling_variant, typo and partial only. It is not a gate input.
- *Metric and intervals:* recall at 1% FPR (flagged = score strictly above the threshold); cluster bootstrap over entities, 2,000 replicates, 95% percentile interval; differences are paired on the same resamples.

**Categories are descriptive.** Per-category and per-attack results are reported with CIs, no significance stars, and are not gate conditions. Any category claim needs at least 100 pairs for that category; for highlighted cells use Benjamini-Hochberg.

**Pre-registered headlines**
- Case A: "A routed encoder + judge system catches [X] of 100 disguised sanctioned names while wrongly flagging [Y] of 1,000 innocent ones; the judge adds +[Z] points on the cases the encoder is unsure about."
- Case B: "A hardened fine-tuned encoder catches [X] of 100 disguised sanctioned names while wrongly flagging [Y] of 1,000 innocent ones; a 1-3B LLM judge adds only [Z]."

## Gate 2 result (2026-10-27): Case B (D-024)
Better baseline encoder + normalize 54.7%; best judge variant Qwen3.5-2B zero-shot 24.7%; difference -30.0 points (95% CI -35.8 to -22.3) at 1% FPR on attacked dev positives, corrected panel (D-023). T = 7 points after the power rerun (D-008 note). The OpenAI judge cannot be assessed at 1% (six-level score; lowest usable FPR about 10%); the owner will revisit with n = 20 samples (open, needs its own entry).

## Gate 3 result (test scored once 2026-10-29; analysis 2026-11-03)

The frozen test scores support the Case B report: the three-seed hardened encoder is the primary result. All numbers below exclude collision pairs. The test panel was pooled from the final frozen scores; the owner accepted the complete blind-sheet review. **48 of 447 pooled rows were labelled same-entity** and removed from the corrected-high negative panel. Results are shown on both the original panel (2,999 non-collision negatives) and the corrected-high gate panel (2,951 negatives). The run manifest records hashes for the score and audit artifacts.

### Baselines at 1% FPR

Recall with 95% entity-cluster bootstrap CIs, using the strict `>` threshold convention:

| System | Original panel | Corrected-high panel |
|---|---:|---:|
| Jaro-Winkler + normalize | 34.6% (31.7–37.1) | 36.3% (33.6–37.8) |
| `encoder_norm` | 54.6% (51.6–58.1) | 57.6% (54.6–60.8) |
| Qwen3.5-2B zero-shot | 22.2% (18.6–29.5) | 22.2% (18.3–29.8) |

The API judge's six-level vote-share score has no reachable 1% operating point. At the next usable point shown by the `>=` operating-point table, it recalls 92.8% at actual FPR 13.1% on the original panel and 11.7% on corrected-high. These are not 1%-FPR results.

### Frozen final system (D-028)

Attacked pooled recall at 1% FPR on corrected-high, compared with the same frozen `encoder_norm` baseline:

| Seed | Attacked recall | Gain vs. baseline (paired 95% CI) | Clean recall | Clean change |
|---|---:|---:|---:|---:|
| `f0w25_norm` | 69.6% | +12.0 points (+7.5 to +14.3) | 93.9% | +6.0 points |
| `f1w25_norm` | 67.6% | +10.0 points (+5.9 to +12.7) | 93.0% | +5.1 points |
| `f2w25_norm` | 68.0% | +10.4 points (+6.4 to +13.9) | 93.6% | +5.7 points |
| **Mean / SD / range** | **68.4% / 1.1 / 67.6–69.6** | **+10.8 points mean gain** | **93.5%** | **+5.6 points mean change** |

The headline is the mean across all three seeds; no test seed is selected. Mean attacked recall by attack is descriptive:

| Attack | Recall |
|---|---:|
| abbreviation | 56.5% |
| affix_strip | 81.1% |
| flooding* | 15.4% |
| homoglyph* | 90.9% |
| inversion | 89.7% |
| legal_suffix | 82.0% |
| middle_truncation | 40.9% |
| phonetic* | 40.2% |
| reorder | 89.1% |
| translit_collapse | 52.0% |
| unicode_norm | 92.0% |
| zero_width | 90.8% |

The three held-out attacks (*) pooled to 44.9% recall, compared with 76.0% for the other attacks, a -31.1 point gap. D-030's SFT ablation was dev-only when this headline was frozen and does not enter it. The original Gate 3 analysis files are `data/results/test_baselines.json`, `test_baselines_corrected_high.json`, `test_final_compare.json`, and `test_final_summary.json`; score and audit hashes are in `data/results/test_run_manifest.json`.

### Separate exploratory challenger analysis

The separately authorized D-033 pass and its 10-row owner-reviewed blind audit are complete. On the new 2,947-negative corrected-high panel, three five-epoch mmBERT seeds averaged **76.9%** attacked recall (SD 0.9 points), while the Qwen one- and three-epoch SFT pipelines reached **86.5%** and **86.3%**. The three-minus-one difference was −0.1 points (paired 95% CI −2.2 to +2.2). These results use a different corrected panel from the original Gate 3 analysis; the frozen three-seed D-028 result above remains the formal headline. See the [supplemental analysis](week7/SUPPLEMENTAL_CHALLENGERS.md) and its [machine report](../data/results/supplemental_challengers/test_report.json).

## Cross-cutting checks (every gate)
- GPU spend and hours to date vs the ledger in [PROJECT_PLAN.md](PROJECT_PLAN.md) (no hard cap, D-005)
- CI green; coverage ≥80% on core modules
- No test-set or gold-slice use for tuning or selection; the original Gate 3 systems were scored once, with the separately authorized D-033 challenger pass kept distinct
- No proprietary data, models, or naming patterns; licenses and attributions per [data/README.md](../data/README.md)
- Claims in docs match the numbers in the latest eval run

## Gate 4 execution boundary (D-036, added after Gate 3)

The original Gate 3 pass and D-033 supplemental pass are complete. Do not run the Week 9 instruction to score new systems on the existing test set. Fit any router band and thresholds on dev only; use saved dev scores for first checks. A newly sourced validation set, if feasible, receives its own data provenance, entity-overlap audit, labels, locked protocol, and score manifest before model outputs are inspected. If it is unavailable, report Gate 4 as a dev-only system study and keep the test claims limited to the frozen reports above. The [Phase 3 protocol](week8/PHASE3_PROTOCOL.md) tracks the new work without rewriting Gate 2 or Gate 3.

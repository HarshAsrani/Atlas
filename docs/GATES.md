# Atlas — Phase Gates

Gates are **go / pivot** checkpoints. Gate 2 is **pre-registered**: its rules below are committed before any baseline result exists, and the only allowed change is the power-check adjustment on Day 14 (see below), logged in [DECISIONS.md](DECISIONS.md) (D-008). Every metric uses cluster-bootstrap 95% CIs (resampling seed entities, not pairs). Gate days move only if the end date moves (D-010).

| Gate | Day | Pass criteria | If it fails (pivot) |
|---|---|---|---|
| **1: Setup** | 7 | Modal endpoint serves a 1B model, <2s · Repo skeleton + CI green · OSS target considered (3 candidates) | Items slip; no scope cut |
| **2: Eval + baselines** | 21 | See Gate 2 table below | Case B path, not a failure |
| **3: Model** | 49 | Case A: judge beats the better of {Jaro-Winkler, hardened encoder} on **band examples**, paired CI lower bound > 0, evaluated once on test · selection done on dev only · full-vs-LoRA and label-only / +rationale / shuffled-rationale ablations reported · 3 seeds on the final config · held-out-attack gap reported · GRPO done or dropped (kill Day 40). Case B: hardened encoder reported with the same rigor and the judge reported as a labeled negative-result ablation | Ship eval suite + baselines + best system as the contribution, with a postmortem |
| **4: System + adversarial** | 63 | Three-layer system end to end · decision traces, prediction logs, latency per path (D-001) · per-strategy degradation table for all 12 attacks, exploratory with CIs · router ablation (encoder-only / judge-only / routed) with cost/recall Pareto and alerts per 10,000 screened · cost per 1K decisions | Route more traffic to the encoder; report honest degradation |
| **5: Deploy + OSS** | 77 | Public Modal URL live, latency reported per path, cold start separate · OSS contribution: merged, in review, **or** a written investigation with a reproduction (D-010) | Keep it open; the investigation counts |
| **6: Ship** | 84 | Design doc 1,500-2,000 words · 60s video · README headline filled with real numbers · clean-clone reproduction passes | Ship what exists |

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

## Cross-cutting checks (every gate)
- GPU spend and hours to date vs the ledger in [PROJECT_PLAN.md](PROJECT_PLAN.md) (no hard cap, D-005)
- CI green; coverage ≥80% on core modules
- No test-set or gold-slice use for tuning or selection; the test set is scored once
- No proprietary data, models, or naming patterns; licenses and attributions per [data/README.md](../data/README.md)
- Claims in docs match the numbers in the latest eval run

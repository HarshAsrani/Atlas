# Atlas — 12-Week Project Plan

**Project:** Atlas: An Adversarially-Evaluated LLM Detection System for High-Stakes Classification
**Duration:** 12 planned weeks at ~30 hrs/week; the end date floats (see [§5 hours ledger](#5-timeline)). Overflow goes to Week 13+, never squeezed into a week.
**Budget:** GPU spend tracked, no hard cap (D-005); $0 software
**Status:** v2.2 (Phase 3 direction updated 2026-11-05 under D-036; original Gate 2 and Gate 3 decisions remain on record)

Related docs: [GATES.md](GATES.md) · [DECISIONS.md](DECISIONS.md) · [weekly files](weeks/README.md)

---

## 1. One-Pager

### What this project is
Atlas is an open study of how well name-screening systems hold up when a name is deliberately disguised. It builds a public, adversarially evaluated detection system for high-stakes classification, with **sanctions name screening** as the first use case, and has four workstreams:

- **Post-training:** SFT and optional GRPO with verifiable rewards
- **Evaluation rigor:** entity-level train/dev/test split, perturbation taxonomy, cluster-bootstrap CIs, adversarial attacker suite, error taxonomy
- **Production engineering:** three-layer system, observability, public deployment on Modal, tested code
- **Open-source contribution:** a worthwhile contribution to vLLM or HF transformers, found by actually serving the judge (skill first, PR second)

### Why this project
Name screening is a widely deployed control. Public work already includes a [large expert-labeled sanctions entity-matching benchmark](https://arxiv.org/html/2603.11051v2) and a [study of LLM screening cascades](https://www.federalreserve.gov/econres/feds/files/2025092pap.pdf). Atlas's narrower contribution is an auditable stress test of deliberate name changes, with entity-separated data, corrected negative labels, held-out attack families, and measured recall, false alerts, latency, and cost for complete pipelines. Its synthetic panel does not estimate performance on real customer traffic.

### What "done" looks like
A reader can:

1. Land on the GitHub repo and read the headline claim in 10 seconds.
2. Hit a public Modal URL and get a decision with confidence and decision trace (encoder-path p99 <500ms; judge-path and cold-start latency reported separately, see [D-001](DECISIONS.md#d-001-latency-slo-vs-llm-judge-cold-starts)).
3. See adversarial eval results against 12 attacker strategies.
4. Find the OSS contribution (merged, in review, or a documented investigation, see D-010).
5. Read a 1,500–2,000 word design doc framed as a customer case study.

### Who can use it
| Audience | What Atlas offers |
|---|---|
| Researchers on matching and robustness | An entity-split evaluation set, a 12-attack suite, baselines with confidence intervals, and a datasheet |
| Practitioners building or buying screening tools | Measured failure modes per attack, a threshold and alert-volume view at a stated prevalence, and a cost/latency picture per path |
| People training or serving small judges | A documented test of when an LLM judge helps over an encoder, a tokenization study, and a contamination probe |

### Headline claim (target)
> "On an entity-separated, OFAC-derived stress test, the frozen hardened encoder catches **68.4 of 100** generated disguised names at a measured **1% benchmark-panel FPR** across three seeds. A separately frozen challenger pass finds **76.9 of 100** for five-epoch mmBERT and **86.5 of 100** for a one-epoch Qwen SFT pipeline on its revised audited panel. The report shows held-out attack failures, shortlist coverage, and measured per-path latency and cost when available. These panel rates are not real-world screening estimates."

Latency and cost numbers always name their path (D-001). F1 appears only in the details.

---

## 2. Executive Summary

Atlas is a 12-week (floating end date), single-person, ~30-hours-a-week initiative to build and publicly ship a detection system together with the evaluation that tests it. The value proposition: open, inspectable evidence about how name-screening systems fail under disguise, with adversarial evaluation, a public deployment, and an open-source contribution as one reproducible whole, not a benchmark in isolation.

Five phases:

| Phase | Weeks | Focus |
|---|---|---|
| 0 | 1 | Setup, Modal deployment, OSS target selection |
| 1 | 2–3 | Eval set (dev + test, 8 perturbation categories, separate negatives panel), 12-strategy adversarial suite, four baselines (incl. Jaro-Winkler) |
| 2 | 4–7 | Tokenization study, contamination probe, serving smoke test; then Case A (SFT judge, optional GRPO) or Case B (hardened encoder), decided at Gate 2 |
| 3 | 8–9 | Three-layer system integration, adversarial evaluation campaign, observability |
| 4 | 10–11 | Public Modal deployment, OSS contribution |
| 5 | 12 | Design doc, demo video, final README |

Each phase ends in an explicit gate ([GATES.md](GATES.md)). If a gate fails, the project pivots: ship what passes, document failed components honestly (a failure postmortem is a deliverable, not an embarrassment).

**Expected outcome:** public repo with tested code, a research demo, adversarial eval suite with results, an OSS PR or documented investigation (D-010), and design doc, all reachable from one README in 10 seconds.

### Phase 2 execution update — 2026-11-05

The Case B experiments and original Gate 3 evaluation are complete. The formal Gate 2 outcome and frozen Gate 3 headline remain the hardened Sentence Transformer encoder; the later SFT and mmBERT challenger results are exploratory and do not replace that result.

- **Completed:** tokenization and contamination studies; Week 4 Qwen serving smoke; Case B encoder hardening and fragility smoke; the one-epoch Qwen LoRA ablation (D-030); Week 6 router/reweighting prototype and first write-up; frozen three-seed D-028 run and original one-pass Gate 3 analysis; and the D-031 dev-only comparison of three five-epoch mmBERT seeds and one- versus three-epoch Qwen SFT.
- **Supplemental analysis complete:** D-033's three mmBERT seeds and both Qwen epoch adapters were scored in one separately authorized Modal call using D-032's adopted Qwen model/tokenizer commit; the historical Qwen training revision remains unknown. All 15 returned files are hashed. The owner reviewed 10 newly pooled rows, accepting four same-entity labels, and the predeclared report is locked. On the new corrected-high panel, mmBERT averages 76.9% attacked recall (SD 0.9 points), Qwen one epoch reaches 86.5%, and Qwen three epochs 86.3%; the Qwen epoch difference has a paired 95% CI spanning zero. See [the supplemental analysis](week7/SUPPLEMENTAL_CHALLENGERS.md). The original Gate 3 scores, manifest, and headline remain unchanged.
- **Phase 2 story:** the formal Case B encoder result now has an exploratory follow-up: stronger encoder training helped, and the Qwen SFT top-five pipeline performed better on this audited benchmark, while the three-epoch extension did not improve corrected-high test recall. Test results did not select a new model or deployment policy. The Qwen test pass lacks a same-shortlist zero-shot control, so its held-out pipeline gain cannot be attributed solely to SFT.
- **Release work remains:** the model card and results post are drafts. D-035 fixes Apache-2.0 for Atlas software and CC BY 4.0 for generated benchmark material. Confirm the model-publishing account and artifact scope before uploading weights. The owner plans to activate Hugging Face PRO when the article is ready; verify that access before publishing the post.
- **Next phase, now started (D-036):** follow the [Phase 3 protocol](week8/PHASE3_PROTOCOL.md). A dev-only D-028 top-five coverage diagnostic is saved in `data/results/dev_d028_top5_coverage.json`; the target name or strong alias appears in the top five for 96.7% of attacked dev queries and 99.6% of clean dev queries. Build and measure one hardened-encoder/Qwen routed pipeline, compare its baselines on the same shortlist and hardware, and seek an independently sourced evaluation sample for any stronger generalization claim. The saved dev comparison already includes zero-shot Qwen on the D-028 shortlist. The original test set will not be rescored or used for router selection.

The exact challenger protocol and outputs are in [CHALLENGER_REPRODUCE.md](CHALLENGER_REPRODUCE.md); the current handoff is [NEXT_SESSION.md](NEXT_SESSION.md).

### Phase 3 claim and decision boundary (D-036)

- **Publishable core:** the original preselected Gate 3 result plus the separately frozen supplemental mmBERT/Qwen test pass, with their different corrected panels and audit provenance shown explicitly. Call the latter a supplemental held-out result; it is not a new original Gate 3 selection.
- **System question:** how much attacked recall can a fixed shortlist and optional judge recover, at what false-alert, latency, and dollar cost? Measure top-five coverage first, then compare encoder-only, judge-on-all-shortlisted, and a single dev-chosen routed policy. Keep three-seed D-028 and mmBERT whole-list results plus both fine-tuned Qwen shortlist pipelines visible in the matched quality and cost views; separate the architectures and the original and supplemental test panels. Use the same candidates where a shortlist is involved, preprocessing, hardware, and stated operating point. The [Week 8 decision brief](week8/DECISION_BRIEF.md) records the first dev-only router sweep.
- **Generalization:** the existing OFAC-derived synthetic panels support benchmark claims. The owner chose a public dataset for the next check; [Week 8 source assessment](week8/PUBLIC_DATASET_ASSESSMENT.md) makes OpenSanctions Pairs the primary expert-labeled pairwise candidate and Tamga a narrower diagnostic after overlap exclusions. A pairwise transfer score will not establish whole-list screening or real-traffic performance. Select the exact slice, license, overlap checks, annotation rubric, sample size, and analysis rule before opening model outputs; if that cannot be done, publish the limitation rather than implying validation.
- **Freeze boundary:** no additional scoring or selection on the original Gate 3 test set. New work uses saved dev artifacts or a newly sealed evaluation with its own manifest. The existing model weights and supplemental source freeze must be archived before changing their hashed code.

---

## 3. Objectives and Goals (SMART)

### Goal 1 — Publish reproducible findings within 16 weeks
- **1.1** A public repo with a one-command reproduction of every headline number by the end of Week 12.
- **1.2** Two write-ups (README plus blog): eval design and baselines by Week 7, results by Week 8.
- **1.3** A dataset and generator release (D-006) by the end of Week 16.

### Goal 2 — Build the public artifact: four workstreams
- **2.1 Post-training:** Case B produced label-only Qwen LoRA SFT as a supplemental ablation, with one- and three-epoch comparisons and bootstrap CIs. Package the adapters and their provenance for release if the owner selects them. Rationale SFT and GRPO belonged to the unchosen Case A path and are not Phase 3 requirements.
- **2.2 Eval rigor:** ship a 700-pair dev and a 700-pair test recall set plus separate negatives panels (3,000 names each), a datasheet, eight perturbation categories (D-013), and a 50-pair gold slice labeled by the owner alone (label noise reported as unmeasured).
- **2.3 Adversarial eval:** ship a 12-strategy attacker suite with per-strategy degradation measurements.
- **2.4 Production engineering:** deploy a public three-layer system on Modal with observability logs and decision traces, meeting the split latency targets in D-001 with no always-warm GPUs.
- **2.5 OSS contribution:** a worthwhile contribution to vLLM or HF transformers (merged, in review, or a documented investigation), with tests and docs where a PR exists. No PR for its own sake.

### Goal 3 — Maintain velocity and quality
- **3.1** Hit each gate on its planned day or move the end date; no squeezing hours.
- **3.2** GPU spend tracked in a ledger against the plan (D-005); no hard cap.
- **3.3** ≥80% test coverage on core modules; CI green on every push.
- **3.4** Every published metric has cluster-bootstrap 95% CIs (resampling seed entities) and is reproducible with one command.

---

## 4. Scope Statement

### In scope
- A sanctions name-screening eval with datasheet and an 8-category perturbation taxonomy (exact, transliteration, alias, native-script alias, common-name false positive, typo, partial, spelling variant; see [taxonomy](week2/PERTURBATION_TAXONOMY.md)): entity-level train/dev/test split, 700-pair dev and test recall sets, separate negatives panels (3,000 names each, incl. hard negatives), collisions and weak aliases reported as separate 'ambiguous' sets.
- Four baselines: Jaro-Winkler/token-set (baseline 0), fine-tuned encoder, 1-3B LLM (Qwen3.5-2B) zero-shot, frontier API (model version pinned).
- A tokenization study (how the 2B and encoder tokenizers see non-Latin scripts, homoglyphs and zero-width characters) and a contamination probe (real vs recombined-name list).
- A 12-strategy adversarial attacker suite: homoglyph, zero-width insertion, Unicode normalization, transliteration collapse, name reordering, middle-name truncation, suffix/prefix stripping, phonetic substitution, abbreviation, legal-entity suffix addition, common-name flooding, ordered-pair inversion.
- A three-layer detection system: fast encoder (BERT-style baseline), LLM judge (1–3B post-trained model), and routing logic between them.
- Case A only: SFT on a 1–3B model (Qwen3.5-2B recommended) on label + input-derived rationale, with teacher traces only for the encoder's uncertain band (D-009). Case B instead hardens the encoder. Chosen at Gate 2.
- Optional GRPO with class-balanced rewards, capped at 40 hours total effort.
- A public Modal deployment with a Streamlit/Gradio demo interface.
- Observability: prediction logs, latency tracking, decision traces (which layer decided).
- An OSS contribution to vLLM or HF transformers, found by serving the judge; a documented investigation counts if no worthwhile PR exists (D-010).
- A router ablation (encoder-only, judge-only, routed) with a cost/recall Pareto and 'alerts per 10,000 screened' at a stated prevalence.
- Public write-ups: README plus a blog, eval rigor first (D-010).
- A 1,500–2,000 word design doc written as a customer case study.
- A 60-second demo video (screen recording + voiceover).

### Out of scope
*(Revisable as the project evolves; changes should be logged in [DECISIONS.md](DECISIONS.md).)*

- **No multi-node or distributed training.** Reproducibility matters more than scale.
- **No second domain.** Sanctions is the first use case. The framework generalizes; no new use cases are added.
- **No full ablation matrix.** A fixed list only: full vs LoRA; label-only vs label+rationale vs shuffled-rationale; router ablation; and, only if GRPO runs, exact-match vs F1-weighted reward.
- **No leaderboard or public submission API.** A dataset release follows D-006.
- **No hybrid router as a separate deliverable.** The three-layer system *is* the routing.
- **No second annotator or inter-annotator study.** The 50-pair gold slice is labeled by the owner alone; label noise is reported as unmeasured and the slice is never used for tuning.
- **No workshop paper or academic publication.** The design doc can be arXiv'd later.
- **No demo video beyond 60 seconds.** Polish is a distraction.
- **No fraud-domain data.** Synthetic/public sanctions data only. The system shape mirrors fraud architecture; the data does not.
- **No proprietary data, models, or naming patterns.** Public and synthetic data only.

### Data provenance
Seed names come from one source: the **public US Treasury OFAC SDN list** (enhanced XML, public domain, with native-script names and name parts; D-006). UN and EU lists are optional later additions. The eight perturbation categories and 12 attacker strategies are generated **programmatically** from those seeds, plus a 50-pair hand-reviewed gold slice. The datasheet must record source lists, retrieval dates, licenses/terms of use, and generation scripts.

---

## 5. Timeline

Weeks are 7 calendar days: Week n = Days 7(n-1)+1 to 7n. Daily detail lives in one file per week: [docs/weeks/](weeks/README.md). Hours are planned work hours at ~30/week; the end date floats (D-010): anything that does not fit moves to Week 13+.

### Hours ledger

| Week | Phase | Key deliverable | Planned h | Gate |
|---|---|---|---|---|
| 1 | 0 | Setup, Modal live, repo/CI (OSS target pending) | 21 | Gate 1 |
| 2 | 1 | Seeds from Treasury XML, entity split, all 7 perturbations, pair builder, CI infra, power check, pre-registered Gate 2 | 29 | |
| 3 | 1 | Dev+test sets, negatives panels, gold slice, 12 attacks, 4 baselines, Gate 2 decision | 33 | Gate 2 (Day 21) |
| 4 | 2 | Case A/B branch; tokenization study; contamination probe; serving smoke test; SFT data (A) or encoder hardening data (B) | 30 | |
| 5 | 2 | SFT exploration runs + rationale ablation (A) / encoder hardening (B); fragility smoke test; Day-30 release decision | 30 | |
| 6 | 2 | Optional GRPO (kill Day 40); router prototype; reweighting protocol; write-up #1 (README + blog) | 28 | |
| 7 | 2 | Final model on dev; 3 seeds; test scored once; held-out-attack gap; HF model; write-up #2 | 30 | Gate 3 |
| 8 | 3 | Three-layer system; router ablation; OSS decision (Day 56) | 30 | |
| 9 | 3 | Public-data transfer decision; matched error taxonomy; datasheet + dataset release; cold-reader README check | 30 | Gate 4 |
| 10 | 4 | Modal deployment + demo; latency per path; cost/1K; scope freeze (Day 70) | 25 | |
| 11 | 4 | OSS contribution work; design doc draft | 25 | Gate 5 |
| 12 | 5 | Design doc, 60s video, final README, clean-clone reproduction | 25 | Gate 6 |
| | | **Total planned** | **336** | |

360 available at 30/week; 24 h (7%) unallocated slack. That is thin on purpose: honest hours, and slips extend the schedule.

### Public hooks (what is shareable, when)
Wk 4 tokenization figure · Wk 5-6 contamination result · Wk 6-7 README + blog #1 (eval design and baselines) · Wk 7 model card + blog #2 (results) · Wk 8-9 router Pareto and dataset release · Wk 11-12 OSS finding.

### Week 1 — Phase 0: Setup (~18 hours)
| Day | Task | Hours |
|---|---|---|
| 2 | Set up Modal account with $500 billing cap | 1 |
| 2 | Deploy a 1B model with vLLM on Modal | 3 |
| 3 | Verify Modal endpoint with a query (<2s response) | 1 |
| 4 | Fork vLLM or HF transformers; read contributing guide | 4 |
| 4 | Identify 3 candidate OSS contributions; pick one | 1 |
| 5 | Create GitHub repo with README skeleton (5 deliverable sections) | 4 |
| 5 | Create eval set, training, and eval harness directories | 1 |
| 6 | Write repo CI skeleton (lint, test, format) | 2 |
| 7 | Gate 1 verification: end-to-end smoke test | 1 |

**Milestone — Gate 1:** Modal endpoint serving a 1B model; repo skeleton live; OSS target selected.

*Weeks 2–12: see [docs/weeks/](weeks/README.md).*

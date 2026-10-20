# Atlas — 12-Week Project Plan

**Project:** Atlas: An Adversarially-Evaluated LLM Detection System for High-Stakes Classification
**Duration:** 12 planned weeks at ~30 hrs/week; the end date floats (see [§5 hours ledger](#5-timeline)). Overflow goes to Week 13+, never squeezed into a week.
**Budget:** GPU spend tracked, no hard cap (D-005); $0 software
**Status:** v2.0 (re-planned Day 9 after two design councils; see [DECISIONS.md](DECISIONS.md))

Related docs: [GATES.md](GATES.md) · [DECISIONS.md](DECISIONS.md) · [weekly files](weeks/README.md)

---

## 1. One-Pager

### What this project is
Atlas is a publicly deployed, adversarially-evaluated detection system for high-stakes classification. It uses **sanctions name screening** as the first use case and demonstrates four skill clusters:

- **Post-training:** SFT and optional GRPO with verifiable rewards
- **Evaluation rigor:** entity-level train/dev/test split, perturbation taxonomy, cluster-bootstrap CIs, adversarial attacker suite, error taxonomy
- **Production engineering:** three-layer system, observability, public deployment on Modal, tested code
- **Open-source contribution:** a worthwhile contribution to vLLM or HF transformers, found by actually serving the judge (skill first, PR second)

### Why now
Strong applied-ML roles increasingly expect public evidence of (a) post-training work, (b) OSS contributions, and (c) shipped, inspectable demos. Atlas is built to produce all three in one artifact, with adversarial-ML thinking and low-latency real-time inference as the through-line.

### What "done" looks like
A reviewer can:

1. Land on the GitHub repo and read the headline claim in 10 seconds.
2. Hit a public Modal URL and get a decision with confidence and decision trace (encoder-path p99 <500ms; judge-path and cold-start latency reported separately, see [D-001](DECISIONS.md#d-001-latency-slo-vs-llm-judge-cold-starts)).
3. See adversarial eval results against 12 attacker strategies.
4. Find the OSS contribution (merged, in review, or a documented investigation, see D-010).
5. Read a 1,500–2,000 word design doc framed as a customer case study.

### Strategic positioning
| Audience | What Atlas shows |
|---|---|
| Stripe Radar | Fraud-style architecture (encoder + LLM judge + adversarial eval) on synthetic sanctions data; adversarial-ML thinking; low-latency inference |
| Mistral / Perplexity | Post-training (SFT/GRPO), eval infrastructure, RL with verifiable rewards, OSS contribution |
| Cohere | Statistical evaluation, robustness analysis, hand-reviewed data, error taxonomy, dataset documentation |
| Modal | Public Modal deployment, customer-style write-up, engineering rigor |

### Headline claim (target)
> "Atlas catches **[X] of 100** disguised sanctioned names while wrongly flagging **[Y] of 1,000** innocent ones, measured on a held-out, adversarially perturbed eval with entity-level confidence intervals. Encoder-path p99 is **[N] ms**; the LLM-judge path and cold start are reported separately. [If Gate 2 = Case A: a 1-3B judge adds +[Z] points on the cases the encoder is unsure about. If Case B: the judge adds only [Z], and a hardened encoder carries the system.] Reproducible with one command."

Latency and cost numbers always name their path (D-001). F1 appears only in the details.

---

## 2. Executive Summary

Atlas is a 12-week (floating end date), single-person, ~30-hours-a-week initiative to build and publicly ship a detection system that demonstrates production ML, post-training, evaluation rigor, and OSS engineering. The value proposition: turn private-style production ML experience into public, inspectable evidence, with adversarial evaluation, public deployment, and an OSS contribution. No target role asks for a benchmark in isolation; they want the combination.

Five phases:

| Phase | Weeks | Focus |
|---|---|---|
| 0 | 1 | Setup, Modal deployment, OSS target selection |
| 1 | 2–3 | Eval set (dev + test, 7 perturbation categories, separate negatives panel), 12-strategy adversarial suite, four baselines (incl. Jaro-Winkler) |
| 2 | 4–7 | Tokenization study, contamination probe, serving smoke test; then Case A (SFT judge, optional GRPO) or Case B (hardened encoder), decided at Gate 2 |
| 3 | 8–9 | Three-layer system integration, adversarial evaluation campaign, observability |
| 4 | 10–11 | Public Modal deployment, OSS contribution |
| 5 | 12 | Design doc, demo video, final README (applications and outreach run alongside from Week 7, not counted as work hours) |

Each phase ends in an explicit gate ([GATES.md](GATES.md)). If a gate fails, the project pivots: ship what passes, document failed components honestly (a failure postmortem is a deliverable, not an embarrassment).

**Expected outcome:** public repo with tested code, deployed demo, adversarial eval suite with results, merged OSS PR, and design doc, all reachable from one README in 10 seconds.

---

## 3. Objectives and Goals (SMART)

### Goal 1 — Land interviews at the target companies within 16 weeks
- **1.1** Submit applications to all five (Mistral, Cohere, Modal, Perplexity, Stripe Radar) by end of Week 12.
- **1.2** At least one first-round interview by end of Week 14.
- **1.3** First-round interviews from at least two companies by end of Week 16.

### Goal 2 — Build a public artifact demonstrating four skill clusters
- **2.1 Post-training:** train and publish a 1–3B model with verifiable-reward SFT and optional GRPO, with bootstrap CIs and ablations.
- **2.2 Eval rigor:** ship a 700-pair dev and a 700-pair test recall set plus separate negatives panels (3,000 names each), a datasheet, seven perturbation categories, and a 50-pair gold slice labeled by the owner alone (label noise reported as unmeasured).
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
- A sanctions name-screening eval with datasheet and a 7-category perturbation taxonomy (exact, transliteration, alias, common-name false positive, typo, partial, spelling variant; see [taxonomy](week2/PERTURBATION_TAXONOMY.md)): entity-level train/dev/test split, 700-pair dev and test recall sets, separate negatives panels (3,000 names each, incl. hard negatives), collisions and weak aliases reported as separate 'ambiguous' sets.
- Four baselines: Jaro-Winkler/token-set (baseline 0), fine-tuned encoder, 1-3B LLM zero-shot, frontier API (model version pinned).
- A tokenization study (how the 1.5B and encoder tokenizers see non-Latin scripts, homoglyphs and zero-width characters) and a contamination probe (real vs recombined-name list).
- A 12-strategy adversarial attacker suite: homoglyph, zero-width insertion, Unicode normalization, transliteration collapse, name reordering, middle-name truncation, suffix/prefix stripping, phonetic substitution, abbreviation, legal-entity suffix addition, common-name flooding, ordered-pair inversion.
- A three-layer detection system: fast encoder (BERT-style baseline), LLM judge (1–3B post-trained model), and routing logic between them.
- Case A only: SFT on a 1–3B model (Qwen2.5-1.5B recommended) on label + input-derived rationale, with teacher traces only for the encoder's uncertain band (D-009). Case B instead hardens the encoder. Chosen at Gate 2.
- Optional GRPO with class-balanced rewards, capped at 40 hours total effort.
- A public Modal deployment with a Streamlit/Gradio demo interface.
- Observability: prediction logs, latency tracking, decision traces (which layer decided).
- An OSS contribution to vLLM or HF transformers, found by serving the judge; a documented investigation counts if no worthwhile PR exists (D-010).
- A router ablation (encoder-only, judge-only, routed) with a cost/recall Pareto and 'alerts per 10,000 screened' at a stated prevalence.
- Public write-ups: README plus a blog, eval rigor first (D-010).
- A 1,500–2,000 word design doc written as a customer case study.
- A 60-second demo video (screen recording + voiceover).
- Resume, LinkedIn, and GitHub profile updates.
- Applications and targeted outreach to roles like the five reference companies, from Week 7. Not counted as work hours.

### Out of scope
*(Revisable as the project evolves; changes should be logged in [DECISIONS.md](DECISIONS.md).)*

- **No multi-node or distributed training.** Reproducibility matters more than scale.
- **No second domain.** Sanctions is the first use case. The framework generalizes; no new use cases are added.
- **No full ablation matrix.** A fixed list only: full vs LoRA; label-only vs label+rationale vs shuffled-rationale; router ablation; and, only if GRPO runs, exact-match vs F1-weighted reward.
- **No leaderboard, public submission API or HF dataset of OpenSanctions rows.** A dataset release, if any, follows D-006.
- **No hybrid router as a separate deliverable.** The three-layer system *is* the routing.
- **No second annotator or inter-annotator study.** The 50-pair gold slice is labeled by the owner alone; label noise is reported as unmeasured and the slice is never used for tuning.
- **No workshop paper or academic publication.** The design doc can be arXiv'd later.
- **No demo video beyond 60 seconds.** Polish is a distraction.
- **No fraud-domain data.** Synthetic/public sanctions data only. The system shape mirrors fraud architecture; the data does not.
- **No proprietary data, models, or naming patterns.** Public and synthetic data only.

### Data provenance
Seed names come from the **public US Treasury OFAC SDN list** (enhanced XML, public domain, with native-script names and name parts); OpenSanctions' cleaned copy (CC BY-NC 4.0) was used for a one-time validation (the XML covers 99.7% of it) and is proposed to be retired after Day 10 (D-006). UN and EU lists are optional later additions. The seven perturbation categories and 12 attacker strategies are generated **programmatically** from those seeds, plus a 50-pair hand-reviewed gold slice. The datasheet must record source lists, retrieval dates, licenses/terms of use, and generation scripts.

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
| 9 | 3 | Full adversarial campaign; error taxonomy; datasheet + dataset release; cold-reader README check | 30 | Gate 4 |
| 10 | 4 | Modal deployment + demo; latency per path; cost/1K; scope freeze (Day 70) | 25 | |
| 11 | 4 | OSS contribution work; design doc draft | 25 | Gate 5 |
| 12 | 5 | Design doc, 60s video, final README, clean-clone reproduction | 25 | Gate 6 |
| | | **Total planned** | **336** | |

360 available at 30/week; 24 h (7%) unallocated slack. That is thin on purpose: honest hours, and slips extend the schedule.

### Public hooks (what is shareable, when)
Wk 4 tokenization figure · Wk 5-6 contamination result · Wk 6-7 README + blog #1 (eval design and baselines) · Wk 7 model card + blog #2 (results) · Wk 8-9 router Pareto and dataset release · Wk 11-12 OSS finding. Targeted outreach (about 2 people per role, with a specific hook) starts after blog #1.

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

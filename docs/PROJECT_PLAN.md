# Atlas — 12-Week Project Plan

**Project:** Atlas: An Adversarially-Evaluated LLM Detection System for High-Stakes Classification
**Duration:** 12 weeks (~360 hours at ~30 hrs/week)
**Budget:** ≤ $500 GPU compute, $0 software
**Status:** Draft v1.1 (living document; see [DECISIONS.md](DECISIONS.md) for open questions)

Related docs: [GATES.md](GATES.md) · [DECISIONS.md](DECISIONS.md)

---

## 1. One-Pager

### What this project is
Atlas is a publicly deployed, adversarially-evaluated detection system for high-stakes classification. It uses **sanctions name screening** as the first use case and demonstrates four skill clusters:

- **Post-training:** SFT and optional GRPO with verifiable rewards
- **Evaluation rigor:** perturbation taxonomy, bootstrap CIs, adversarial attacker suite, error taxonomy
- **Production engineering:** three-layer system, observability, public deployment on Modal, tested code
- **Open-source contribution:** a merged PR to vLLM or HF transformers

### Why now
Strong applied-ML roles increasingly expect public evidence of (a) post-training work, (b) OSS contributions, and (c) shipped, inspectable demos. Atlas is built to produce all three in one artifact, with adversarial-ML thinking and low-latency real-time inference as the through-line.

### What "done" looks like
A reviewer can:

1. Land on the GitHub repo and read the headline claim in 10 seconds.
2. Hit a public Modal URL and get a decision with confidence and decision trace (encoder-path p99 <500ms; judge-path and cold-start latency reported separately, see [D-001](DECISIONS.md#d-001-latency-slo-vs-llm-judge-cold-starts)).
3. See adversarial eval results against 12 attacker strategies.
4. Find the merged (or in-active-review) OSS PR.
5. Read a 1,500–2,000 word design doc framed as a customer case study.

### Strategic positioning
| Audience | What Atlas shows |
|---|---|
| Stripe Radar | Fraud-style architecture (encoder + LLM judge + adversarial eval) on synthetic sanctions data; adversarial-ML thinking; low-latency inference |
| Mistral / Perplexity | Post-training (SFT/GRPO), eval infrastructure, RL with verifiable rewards, OSS contribution |
| Cohere | Statistical evaluation, robustness analysis, hand-reviewed data, error taxonomy, dataset documentation |
| Modal | Public Modal deployment, customer-style write-up, engineering rigor |

### Headline claim (target)
> "Atlas achieves [X]% F1 on a 700-pair adversarial sanctions screening eval at <[latency]ms p99 and $[Y]/1K decisions, with a documented robustness margin against 12 attacker perturbation strategies. The system uses a fast encoder for known patterns and a 1–3B LLM judge trained with verifiable-reward RL for ambiguous cases. Open-sourced with a merged vLLM PR, deployed publicly on Modal, and reproducible with one command."

---

## 2. Executive Summary

Atlas is a 12-week, single-person, ~360-hour, ≤$500-GPU initiative to build and publicly ship a detection system that demonstrates production ML, post-training, evaluation rigor, and OSS engineering. The value proposition: turn private-style production ML experience into public, inspectable evidence, with adversarial evaluation, public deployment, and an OSS contribution. No target role asks for a benchmark in isolation; they want the combination.

Five phases:

| Phase | Weeks | Focus |
|---|---|---|
| 0 | 1 | Setup, outside-activities clearance, Modal deployment, OSS target selection |
| 1 | 2–3 | Eval set (700 pairs, 6 perturbation categories), 12-strategy adversarial suite, three baselines |
| 2 | 4–7 | SFT training and optional GRPO with verifiable rewards |
| 3 | 8–9 | Three-layer system integration, adversarial evaluation campaign, observability |
| 4 | 10–11 | Public Modal deployment, merged OSS PR |
| 5 | 12 | Design doc, demo video, applications, distribution |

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
- **2.2 Eval rigor:** ship a 700-pair eval set with datasheet, six perturbation categories, and a 50-pair hand-reviewed gold slice.
- **2.3 Adversarial eval:** ship a 12-strategy attacker suite with per-strategy degradation measurements.
- **2.4 Production engineering:** deploy a public three-layer system on Modal with observability logs and decision traces, meeting the split latency targets in D-001 with no always-warm GPUs.
- **2.5 OSS contribution:** submit and merge (or reach active review on) a PR to vLLM or HF transformers, with tests and docs.

### Goal 3 — Maintain velocity and quality
- **3.1** Hit all six phase gates within ±2 days.
- **3.2** Total GPU spend ≤ $500.
- **3.3** ≥80% test coverage on core modules; CI green on every push.
- **3.4** Every published metric has bootstrap 95% CIs and is reproducible with one command.

---

## 4. Scope Statement

### In scope
- A 700-pair sanctions name-screening eval set with datasheet and perturbation taxonomy (6 categories: exact match, transliteration, alias, common-name false positive, typo, partial match).
- A 12-strategy adversarial attacker suite: homoglyph, zero-width insertion, Unicode normalization, transliteration collapse, name reordering, middle-name truncation, suffix/prefix stripping, phonetic substitution, abbreviation, legal-entity suffix addition, common-name flooding, ordered-pair inversion.
- A three-layer detection system: fast encoder (BERT-style baseline), LLM judge (1–3B post-trained model), and routing logic between them.
- SFT on a 1–3B model (Qwen2.5-1.5B recommended) with verifiable-reward data.
- Optional GRPO with class-balanced rewards, capped at 40 hours total effort.
- A public Modal deployment with a Streamlit/Gradio demo interface.
- Observability: prediction logs, latency tracking, decision traces (which layer decided).
- An OSS PR to vLLM or HF transformers (bug fix, typing improvement, small feature, or tests + docs).
- A 1,500–2,000 word design doc written as a customer case study.
- A 60-second demo video (screen recording + voiceover).
- Resume, LinkedIn, and GitHub profile updates.
- Applications to all five target companies with personalized outreach.

### Out of scope
*(Revisable as the project evolves; changes should be logged in [DECISIONS.md](DECISIONS.md).)*

- **No multi-node or distributed training.** Reproducibility matters more than scale.
- **No second domain.** Sanctions is the first use case. The framework generalizes; no new use cases are added.
- **No full ablation matrix.** Two ablations max: full vs LoRA; exact-match vs F1-weighted reward.
- **No leaderboard or public submission API.**
- **No hybrid router as a separate deliverable.** The three-layer system *is* the routing.
- **No inter-annotator agreement study.** Single-annotator gold slice (50 pairs) with bootstrap CIs is the floor.
- **No workshop paper or academic publication.** The design doc can be arXiv'd later.
- **No demo video beyond 60 seconds.** Polish is a distraction.
- **No fraud-domain data.** Synthetic/public sanctions data only. The system shape mirrors fraud architecture; the data does not.
- **No proprietary data, models, or naming patterns.** Public and synthetic data only.

### Data provenance
Seed names come from **public sanctions lists** (e.g., OFAC SDN, UN Consolidated, EU Consolidated). The six perturbation categories and 12 attacker strategies are generated **programmatically** from those seeds, plus a 50-pair hand-reviewed gold slice. The datasheet must record source lists, retrieval dates, licenses/terms of use, and generation scripts.

---

## 5. Timeline

| Week | Phase | Key Deliverable | Gate |
|---|---|---|---|
| 1 | 0 | Setup, clearance, Modal live, OSS target selected | Gate 1 |
| 2 | 1 | Eval set (500 pairs) + perturbation taxonomy | — |
| 3 | 1 | Eval set (700 pairs) + 12 adversarial strategies + 3 baselines | Gate 2 |
| 4 | 2 | SFT data curated (5,000 examples) | — |
| 5 | 2 | SFT runs complete (2–3 runs, full vs LoRA) | — |
| 6 | 2 | Optional GRPO setup + first run | — |
| 7 | 2 | Final SFT/GRPO model + adversarial re-eval | Gate 3 |
| 8 | 3 | Three-layer system integrated + observability | — |
| 9 | 3 | Adversarial eval campaign complete (per-strategy degradation) | Gate 4 |
| 10 | 4 | Modal demo live at public URL | — |
| 11 | 4 | OSS PR merged or in active review | Gate 5 |
| 12 | 5 | Design doc + video + applications submitted | Gate 6 |

### Week 1 — Phase 0: Setup (~21 hours)
| Day | Task | Hours |
|---|---|---|
| 1 | Read the employer's outside-activities policy end-to-end | 2 |
| 1 | Email compliance with project description; save reply | 1 |
| 2 | Set up Modal account with $500 billing cap | 1 |
| 2 | Deploy a 1B model with vLLM on Modal | 3 |
| 3 | Verify Modal endpoint with a query (<2s response) | 1 |
| 4 | Fork vLLM or HF transformers; read contributing guide | 4 |
| 4 | Identify 3 candidate OSS contributions; pick one | 1 |
| 5 | Create GitHub repo with README skeleton (5 deliverable sections) | 4 |
| 5 | Create eval set, training, and eval harness directories | 1 |
| 6 | Write repo CI skeleton (lint, test, format) | 2 |
| 7 | Gate 1 verification: end-to-end smoke test | 1 |

**Milestone — Gate 1:** outside-activities clearance in writing; Modal endpoint serving a 1B model; repo skeleton live; OSS target selected.

*Weeks 2–12 will be broken down in the same format as each week approaches.*

# Atlas — Decision Log

Lightweight ADR log. Status: **Open** / **Decided**.

## D-001: Latency SLO vs LLM-judge cold starts
**Status:** Decided
**Decision:** No always-warm GPU containers (`min_containers=0` for GPU functions); no extra GPU hours spent on latency. Latency is measured and reported in separate parts instead:
- **Encoder path:** the p99 <500ms target applies here. Run the encoder on a CPU container or a scale-to-zero container, and measure it warm.
- **Judge path:** measured on a warm replica for a short benchmark window only (a burst of requests after one warm-up request), reported as its own p50/p99.
- **Cold start:** reported separately as its own number. It is not folded into p99, and the README and demo UI say so.
- The headline claim states which path each latency number refers to.
**First measurement (Week 1, L4, Qwen2.5-1.5B):** cold start ~189s (image start + model load); warm request 0.31s.
**Rationale:** Keeps idle GPU cost at zero and protects the $500 cap, and reports are honest because each number is labeled.
**Revisit if:** the demo feels unusable at cold start; consider a short keep-alive window during interviews only, with the cost logged.

## D-002: Data sources
**Status:** Decided
Public sanctions lists as seeds + programmatic perturbations + 50-pair hand-reviewed gold slice. Record terms of use in the datasheet.

## D-003: Documentation format
**Status:** Decided
Markdown in `/docs`, version-controlled with the code.

## D-004: Timeline wording in Goal 1
**Status:** Decided
Goal 1 horizon is **16 weeks**, matching Objective 1.3. Objective 1.2 (first interview by Week 14) stays as an intermediate milestone.

## D-005: GPU budget is $30 of credits, not $500
**Status:** Deferred (not a blocker). The $30 cap is an experiment to see how long free credits last; raise it whenever needed.
**Context:** The plan assumes up to $500 GPU spend; the Modal billing cap is $30 (free credits). Qwen2.5-1.5B on an L4 only needs a few dollars for serving tests, but SFT runs (full vs LoRA), optional GRPO, and the adversarial campaign will use far more.
**Options:** (1) keep $30 and shrink scope: LoRA-only SFT, drop GRPO and the full-vs-LoRA ablation; (2) top up the cap later when training starts (Wk 4); (3) use free/cheaper compute for training (e.g. Colab/Kaggle) and Modal only for serving.
**Revisit:** when spend nears the cap, or before training starts (Wk 4).

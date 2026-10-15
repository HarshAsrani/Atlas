# Atlas

An open detection system that mirrors fraud/risk architecture in public. Three layers, 12 adversarial perturbation strategies, bootstrap CIs on every metric. Synthetic and public data only.

> **Headline claim (placeholder, filled at Gate 6):** Atlas achieves **[X]% F1** on a 700-pair adversarial sanctions-screening eval, with encoder-path p99 **<500ms**, **$[Y]/1K decisions**, and a documented robustness margin against 12 attacker strategies. Latency is reported per path (encoder / judge / cold start), see [D-001](docs/DECISIONS.md).

**Status:** Week 1 (Phase 0, setup). See [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md) and [docs/GATES.md](docs/GATES.md).

## Deliverables

| # | Deliverable | Location | Status |
|---|---|---|---|
| 1 | Eval set: 700 pairs, 6 perturbation categories, datasheet | [`data/`](data), [`eval/`](eval) | Not started (Wk 2-3) |
| 2 | Adversarial suite: 12 attacker strategies with per-strategy degradation | [`eval/`](eval) | Not started (Wk 3, 9) |
| 3 | Trained model: SFT (+ optional GRPO) 1-3B judge | [`training/`](training) | Not started (Wk 4-7) |
| 4 | Three-layer system, public Modal demo, observability | [`src/atlas/`](src/atlas) | Serving scaffold (Wk 1) |
| 5 | OSS PR (vLLM or HF transformers) + design doc | [`docs/`](docs) | Not started (Wk 11-12) |

## Quickstart

```bash
python3 -m venv .venv && source .venv/bin/activate   # recommended
make install        # dev + serve extras (uses python3 -m pip)
make check          # ruff lint, format check, tests
python3 -m modal setup   # one-time, authenticates your Modal account
make deploy         # deploys the vLLM server (scales to zero; no warm GPUs)
ATLAS_URL=https://<your-workspace>--atlas-vllm-serve.modal.run make smoke
```

## Repo layout

```
src/atlas/     package: serving, smoke-test logic (later: encoder, judge, router)
scripts/       runnable entry points
tests/         pytest suite (coverage target >=80% on core modules)
data/          eval + training data (generated; see datasheet when added)
eval/          eval harness and attacker suite
training/      SFT / GRPO code
docs/          plan, gates, decisions, weekly checklists
```

## Data and provenance

Public sanctions lists plus programmatic perturbations only; no proprietary data, models, or naming patterns.

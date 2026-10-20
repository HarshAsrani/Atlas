# Atlas

An open detection system that mirrors fraud/risk architecture in public. Three layers, 12 adversarial perturbation strategies, bootstrap CIs on every metric. Synthetic and public data only.

> **Headline claim (placeholder, filled at Gate 6):** Atlas catches **[X] of 100** disguised sanctioned names while wrongly flagging **[Y] of 1,000** innocent ones on a held-out, adversarially perturbed eval, with encoder-path p99 **[N] ms** (judge path and cold start reported separately, see [D-001](docs/DECISIONS.md)). Reproducible with one command.

**Status:** Week 2 (Phase 1, eval foundation). Weekly plan: [docs/weeks/](docs/weeks/README.md). See [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md) and [docs/GATES.md](docs/GATES.md).

## Deliverables

| # | Deliverable | Location | Status |
|---|---|---|---|
| 1 | Eval set: entity-split dev/test, 7 perturbation categories, negatives panel, datasheet | [`data/`](data), [`eval/`](eval) | In progress (Wk 2-3) |
| 2 | Adversarial suite: 12 attacker strategies with per-strategy degradation | [`eval/`](eval) | Not started (Wk 3, 9) |
| 3 | Trained model: SFT (+ optional GRPO) 1-3B judge | [`training/`](training) | Not started (Wk 4-7) |
| 4 | Three-layer system, public Modal demo, observability | [`src/atlas/`](src/atlas) | Serving scaffold (Wk 1) |
| 5 | OSS contribution (vLLM or HF transformers) + design doc | [`docs/`](docs) | Not started (Wk 11-12) |

## Quickstart

```bash
make install        # dev + serve extras
make check          # ruff lint, format check, tests
modal setup         # one-time, authenticates your Modal account
make deploy         # deploys the vLLM server (scales to zero; no warm GPUs)
ATLAS_URL=https://<your-workspace>--atlas-vllm-serve.modal.run make smoke
```

## Repo layout

```
src/atlas/     package: serving, smoke-test logic (later: encoder, judge, router)
scripts/       runnable entry points
tests/         pytest suite (coverage target >=80% on core modules)
data/          raw sources (raw/opensanctions, raw/treasury), splits, generated sets; see data/README.md for licenses
eval/          eval harness and attacker suite
training/      SFT / GRPO code
docs/          plan, gates, decisions, weeks/ (one file per week), week2/ taxonomy
```

## Data and provenance

Public sanctions lists plus programmatic perturbations only; no proprietary data, models, or naming patterns. Sources and licenses: [data/README.md](data/README.md). The OpenSanctions-derived data is CC BY-NC 4.0 (non-commercial). Not for real compliance use.

# Atlas

An open detection system that mirrors fraud/risk architecture in public. Three layers, 12 adversarial perturbation strategies, bootstrap CIs on every metric. Synthetic and public data only.

> **Headline claim (placeholder, filled at Gate 6):** Atlas catches **[X] of 100** disguised sanctioned names while wrongly flagging **[Y] of 1,000** innocent ones on a held-out, adversarially perturbed eval, with encoder-path p99 **[N] ms** (judge path and cold start reported separately, see [D-001](docs/DECISIONS.md)). Reproducible with one command.

**Status:** end of Week 3 (Day 21). Dev set, 12 attacks, five baselines and the Gate 2 comparison are done on dev: **Case B** (a hardened encoder is the path; D-024). The test set is built and not scored. Replicate every step: [docs/REPRODUCE.md](docs/REPRODUCE.md). Next: [docs/NEXT_SESSION.md](docs/NEXT_SESSION.md). Weekly plan: [docs/weeks/](docs/weeks/README.md). See [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md) and [docs/GATES.md](docs/GATES.md).

## Deliverables

| # | Deliverable | Location | Status |
|---|---|---|---|
| 1 | Eval set: entity-split dev/test, 8 perturbation categories, negatives panel, datasheet | [`data/`](data), [`src/atlas/`](src/atlas) | Dev done and audited; test built, not scored (Wk 3) |
| 2 | Adversarial suite: 12 attacker strategies with per-strategy degradation | [`src/atlas/attacks.py`](src/atlas/attacks.py) | 12 attacks built and scored on dev (Wk 3); held-out analysis Wk 9 |
| 3 | Trained model: SFT (+ optional GRPO) 1-3B judge | [`training/`](training) | Not started (Wk 4-7) |
| 4 | Three-layer system, public Modal demo, observability | [`src/atlas/`](src/atlas) | Serving scaffold (Wk 1) |
| 5 | OSS contribution (vLLM or HF transformers) + design doc | [`docs/`](docs) | Not started (Wk 11-12) |

## Quickstart

```bash
make install        # dev, serve and analysis extras
make check          # ruff lint, format check, tests
git lfs pull        # the OFAC XML is Git LFS
make verify         # rebuild the deterministic dev files and compare with the committed ones
make report gate2 tables   # dev metrics, Gate 2 comparison, side tables (from committed scores)
modal setup         # one-time, authenticates your Modal account
make deploy         # deploys the vLLM server (scales to zero; no warm GPUs)
ATLAS_URL=https://<your-workspace>--atlas-vllm-serve.modal.run make smoke
```

For OpenAI API judging, copy `.env.example` to `.env` and fill in `OPENAI_API_KEY`. Python scripts
load that file automatically; the API base URL and chat-completions endpoint are configurable
there too. Exported shell values take precedence. `.env` is ignored by Git.

## Repo layout

```
src/atlas/     package: seeds, split, perturbations, pairs, attacks, baselines, encoder, judges, stats, serving
scripts/       one entry point per step; docs/REPRODUCE.md gives the order and the commands
tests/         pytest suite (coverage target >=80% on core modules)
data/          raw Treasury OFAC data, splits, pairs, scores (results/), panel audit (audit/); see data/README.md
training/      SFT / GRPO code
docs/          plan, gates, decisions, weeks/ (one file per week), week2/ taxonomy
```

## Data and provenance

Public sanctions lists plus programmatic perturbations only; no proprietary data, models, or naming patterns. Source and terms: [data/README.md](data/README.md) (US Treasury OFAC SDN list). Not for real compliance use.

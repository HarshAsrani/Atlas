# Atlas

Atlas studies multilingual name matching under adversarial spelling changes using public sanctions-list data. The evaluation uses 12 generated attacks, an entity-level split, an audited negative panel, and entity-cluster bootstrap intervals. It is a research benchmark, not a compliance product.

> **Gate 3 test result:** the frozen three-seed hardened encoder reached **68.4% mean attacked recall at 1% FPR** on the corrected-high test panel (SD 1.1 points; range 67.6–69.6), with 93.5% mean clean recall. Recall was 44.9% on the three attacks held out of training, versus 76.0% on the other attacks. These are generated evaluation pairs, not a real-world customer sample. See [the Gate 3 report](docs/GATES.md).

> **Exploratory follow-up:** after a separate owner-reviewed audit, three five-epoch mmBERT seeds averaged **76.9%** attacked recall (SD 0.9 points), and one- and three-epoch Qwen SFT pipelines reached **86.5%** and **86.3%** on the 2,947-negative corrected-high supplemental panel. The Qwen epoch difference was −0.1 points (paired 95% CI −2.2 to +2.2). This does not revise the formal Gate 3 headline. See [the supplemental analysis](docs/week7/SUPPLEMENTAL_CHALLENGERS.md).

**Status:** The original Gate 3 and separately authorized supplemental challenger analyses are complete and frozen. The formal Gate 2 outcome remains Case B, and the original three-seed encoder result remains the primary Gate 3 finding. Phase 3 has a saved dev top-five coverage check, a [matched L4 reference-runtime study](docs/week8/LIVE_LATENCY.md), and an [exploratory external pair comparison](docs/week9/EXPLORATORY_RESULTS.md). All three optimized Qwen active-decision repeat gates failed. The proxy-authenticated research endpoint therefore uses D-028 for active decisions and shows Qwen only in shadow mode. A [matched five-path warm load](docs/week10/DEPLOYED_MEASUREMENT.md) measured serial and 1/4/8/16-client latency, throughput, and rate-based cost estimates on the same 300 dev names. Cold-start comparison, stronger external validation, and model/dataset publication remain open. Reproduction steps and hashes are in [docs/REPRODUCE.md](docs/REPRODUCE.md) and [docs/CHALLENGER_REPRODUCE.md](docs/CHALLENGER_REPRODUCE.md). Current handoff: [docs/NEXT_SESSION.md](docs/NEXT_SESSION.md).

## Deliverables

| # | Deliverable | Location | Status |
|---|---|---|---|
| 1 | Entity-split evaluation set, attacks, and audited negatives | [`data/`](data), [`src/atlas/`](src/atlas), [`docs/DATASHEET.md`](docs/DATASHEET.md) | Dev and test evaluation complete; dataset release preparation remains |
| 2 | Hardened multilingual encoder and challengers | [`models/`](models), [D-028 card](docs/week7/MODEL_CARD.md), [mmBERT card](docs/week12/MMBERT_MODEL_CARD_DRAFT.md), [Qwen card](docs/week12/QWEN_ADAPTER_CARD_DRAFT.md) | Three D-028 and three mmBERT seeds plus two Qwen adapters evaluated; weights remain local and unpublished |
| 3 | Router, serving, and observability | [`scripts/phase3_live_inference.py`](scripts/phase3_live_inference.py), [Phase 3 protocol](docs/week8/PHASE3_PROTOCOL.md), [endpoint study](docs/week10/DEPLOYED_MEASUREMENT.md) | D-028 active endpoint deployed behind proxy authentication; five-path warm load complete; cold-start comparison remains open |
| 4 | Evaluation and results write-ups | [`docs/week6/README_BLOG_DRAFT.md`](docs/week6/README_BLOG_DRAFT.md), [results draft v2](docs/week7/RESULTS_BLOG_DRAFT_V2.md) | Local drafts; not published |
| 5 | OSS investigation and design doc | [OSS investigation](docs/week11/OSS_INVESTIGATION.md), [design draft](docs/week11/DESIGN_DRAFT.md) | Investigation and 1,500–2,000-word design draft prepared; OSS work deferred and Gate 5 review remains |

## Measured warm endpoint

At 16 concurrent clients on the deployed L4 service, each path handled the same 300 balanced dev names once. These are client end-to-end latencies from separate warm sessions; the rate column estimates a busy window from published resource rates, not a Modal bill or production cost.

| Path | p50 / p99 | Completed/s | Estimated $ / 1,000 |
|---|---:|---:|---:|
| D-028 active | 823 / 1,516 ms | 11.35 | 0.0263 |
| mmBERT score only | 970 / 1,746 ms | 9.43 | 0.0317 |
| Qwen one epoch, always-on shadow | 1,235 / 2,225 ms | 7.46 | 0.0781 |
| Qwen three epochs, always-on shadow | 2,087 / 3,872 ms | 4.37 | 0.0684 |
| Qwen three epochs, routed-band shadow | 1,280 / 2,570 ms | 7.46 | 0.0401 |

Every pass completed 300/300 requests with zero errors. The routed band invoked Qwen for 76/300 of these names; its result did not control alerts. One cold retry completed one of three planned rounds before a gateway preemption; a subsequent retry stopped on a connection read error. A repeated cold-start comparison remains open. The full table, method, and limits are in the [deployed measurement](docs/week10/DEPLOYED_MEASUREMENT.md).

## Check this checkout

```bash
python3 -m venv .venv
source .venv/bin/activate
git lfs pull        # the OFAC XML is Git LFS
make install        # local test, analysis, and Modal dependencies
make check          # lint, format check, and tests
make verify         # deterministic dev rebuild; no GPU or API call
```

Read the [formal Gate 3 result](docs/GATES.md), [separate challenger result](docs/week7/SUPPLEMENTAL_CHALLENGERS.md), and [current handoff](docs/NEXT_SESSION.md) before running an experiment. The [code map](scripts/README.md) points to the relevant modules and commands; the [reproduction guide](docs/REPRODUCE.md) records the full historical pipeline. The original and supplemental test scorers are frozen and should not be rerun.

## Historical Gate 1 server smoke

This deploys the older Qwen2.5 vLLM smoke server, not the current challenger pipelines:

```bash
modal setup
make deploy
ATLAS_URL=https://<your-workspace>--atlas-vllm-serve.modal.run make smoke
```

The deployed web endpoint requires a [Modal proxy token](https://modal.com/docs/guide/webhook-proxy-auth).
Create one in the workspace settings and put its ID and secret in `MODAL_PROXY_TOKEN_ID` and
`MODAL_PROXY_TOKEN_SECRET` in `.env`; the smoke command sends them as Modal proxy-auth headers.

Historical API runs are documented in [REPRODUCE.md](docs/REPRODUCE.md). If reproducing an authorized dev run, copy `.env.example` to `.env` and fill in `OPENAI_API_KEY`; scripts load it automatically, and exported shell values take precedence. `.env` is ignored by Git. The original test API pass is closed.

## Repo layout

```
src/atlas/     package: seeds, split, perturbations, pairs, attacks, baselines, encoder, judges, stats, serving
scripts/       experiment entry points; scripts/README.md maps them to reusable modules
tests/         pytest suite (coverage target >=80% on core modules)
data/          raw Treasury OFAC data, splits, pairs, scores (results/), panel audit (audit/); see data/README.md
training/      experimental judge-SFT code
docs/          plan, gates, decisions, weeks/ (one file per week), week2/ taxonomy
```

## Data and provenance

The primary benchmark uses the public US Treasury OFAC SDN list and programmatic perturbations; source and terms are in [data/README.md](data/README.md). A separate exploratory comparison uses the gated, CC BY-NC OpenSanctions Pairs snapshot; its raw rows and selected pair labels stay local. Neither result is for real compliance use.

## Licenses

Atlas-authored software and documentation are under [Apache-2.0](LICENSE). Atlas-generated benchmark material in `data/splits/`, `data/pairs/`, `data/train/`, and `data/audit/` is under [CC BY 4.0](data/LICENSE.md), to the extent Atlas holds rights in it. The raw OFAC files and public-domain source facts are outside that grant. Model checkpoints and adapters have separate upstream license obligations; see [release readiness](docs/week7/RELEASE_READINESS.md).

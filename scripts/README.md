# Code map

`src/atlas/` holds reusable logic; `scripts/` holds commands that load files, call that logic, and write artifacts. The Makefile names the common workflows. Most scripts are historical experiment entry points, so the saved commands and paths stay stable for provenance.

| Work | Reusable code | Main commands |
|---|---|---|
| Source data and entity split | `seeds.py`, `split.py`, `pairs.py`, `perturb.py`, `attacks.py` | `make_split.py`, `make_pairs.py`, `make_attacked.py` |
| Training data and encoders | `trainpairs.py`, `encoder.py`, `baselines.py`, `fusion.py` | `make_train_pairs.py`, `train_encoder.py`, `score_systems.py`, `score_fusion.py` |
| Judge and shortlist | `judge.py`, `api_judge.py` | `make_candidates.py`, `score_judge.py`, `train_judge_sft.py`, `score_api_judge.py` |
| Metrics and audits | `stats.py`, `evalio.py`, `power.py` | `report_baselines.py`, `compare_arms.py`, `seed_summary.py`, `make_pool_review.py` |
| Challenger analysis | same modules above | `report_model_challengers.py`, `make_supplemental_audit.py`, `lock_supplemental_audit.py`, `report_supplemental_challengers.py` |
| Phase 3 first check | saved dev candidates and OFAC names | `phase3_shortlist_coverage.py` (dev-only; writes `dev_d028_top5_coverage.json`) |
| Phase 3 decision sweep | saved aligned dev scores | `phase3_dev_router.py` (dev-only; writes `dev_phase3_router_sweep.json`; no inference) |
| Phase 3 selected trace | `phase3_router_policy.py` pure policy and saved dev scores | `python -m scripts.phase3_router_trace` (writes a per-query dev trace and manifest; no inference) |
| Remote runs and serving | `serving/modal_app.py`, `smoke.py` | `modal_judge_sft.py`, `modal_model_challengers.py`, `modal_supplemental_challengers.py`, `modal_serving_smoke.py` |

Start with [the README](../README.md) for the current result and safe checks. Use [the reproduction guide](../docs/REPRODUCE.md) for the original experiment, [the challenger guide](../docs/CHALLENGER_REPRODUCE.md) for mmBERT/Qwen, and [the gate report](../docs/GATES.md) for the formal test result. `docs/DECISIONS.md` records why configurations were chosen; it is not a runbook.

The original Gate 3 and supplemental test scorers have already run. Reanalyse their saved scores only; do not start another test scorer. The supplemental freeze hashes the Makefile, selected scripts, and all `src/atlas/*.py` files. Preserve those exact files until their snapshot is committed or otherwise archived, then make later code changes in a separate revision.

The new Phase 3 scripts run as modules from the repository root: `python -m scripts.phase3_dev_router` for the saved-dev sweep, then `python -m scripts.phase3_router_trace` for the owner-chosen dev trace. They refuse to overwrite their outputs.

# Local checkout inventory — 2026-12-20

This is an internal review aid, not a public release manifest. It describes Atlas work present in the `phase3-endpoint-load` checkout on 2026-12-20. No file in this list is automatically approved for commit or publication. The checkout has continued to change; use `git status` for its current state.

## Modified tracked files

- `Phase3.mk`: commands for planning, deploying, demonstrating, load-testing, and retrying cold starts on the Phase 3 endpoint.
- `README.md`: reports the research endpoint, warm load results, challenger cards, and outstanding release work.
- `docs/DATASHEET.md`: updates dataset release, attribution, and maintenance notes.
- `docs/DECISIONS.md`: adds D-047, the D-028 active / Qwen shadow endpoint decision.
- `docs/GATES.md`: records that warm tests completed and Gate 5 remains open because of incomplete cold measurements.
- `docs/NEXT_SESSION.md`: updates the handoff for endpoint measurements, cold retries, and release preparation.
- `docs/week10/LOAD_PROTOCOL.md`: updates the protocol status after the warm measurements.
- `docs/week11/DESIGN_DRAFT.md`: incorporates the completed warm study and clarifies the provisional router.
- `docs/week7/MODEL_CARD.md`: links the separate challenger cards.
- `docs/week7/RELEASE_READINESS.md`: updates model packaging and publication status.
- `docs/week7/RESULTS_BLOG_DRAFT_V2.md`: incorporates the warm endpoint and external-pair results.
- `docs/week9/EXPLORATORY_RESULTS.md`: adds a post-hoc, cross-fitted F1 diagnostic.
- `docs/weeks/WEEK10.md`: records endpoint preparation, deployment, warm load, and cold attempts.
- `docs/weeks/WEEK11.md`: updates design-document and Gate 5 status.
- `docs/weeks/WEEK12.md`: updates release-package, model-card, and demo preparation.
- `scripts/README.md`: updates the code map for Phase 3 endpoint work.

## Untracked Atlas code and tests

- `scripts/modal_phase3_endpoint.py`: the proxy-authenticated Modal gateway and model workers.
- `scripts/phase3_endpoint_core.py`: request/response and endpoint policy helpers.
- `scripts/phase3_endpoint_plan.py`: locks the endpoint workload, configuration, and input hashes.
- `scripts/phase3_endpoint_load.py`: exercises and records the warm and cold endpoint paths.
- `scripts/phase3_endpoint_cold_retry.py`: persists each cold result and stops on the first failure.
- `scripts/phase3_endpoint_qwen_continue.py`: runs separately locked Qwen warm-load continuations.
- `scripts/phase3_endpoint_demo.py`: requests a research endpoint demonstration.
- `scripts/phase3_opensanctions_f1_diagnostic.py`: computes the exploratory F1 diagnostic from saved scores; this session reformatted it, with the original source preserved separately.
- `tests/test_phase3_endpoint_core.py` and `tests/test_phase3_endpoint_load.py`: tests of the endpoint helpers and load client.

## Untracked Atlas result and plan files

These JSON files preserve plans, measurements, failures, and the model-file manifest. They are not interchangeable or disposable: the different Qwen and cold files retain separate attempts.

- Endpoint setup and warm-load records: `data/results/phase3_endpoint_plan.json`, `phase3_endpoint_smoke_record.json`, and `phase3_endpoint_load.json`.
- Qwen continuations: `data/results/phase3_endpoint_qwen_band_load.json`, `phase3_endpoint_qwen_band_plan.json`, `phase3_endpoint_qwen_continuation_plan.json`, `phase3_endpoint_qwen_load.json`, `phase3_endpoint_qwen_load_retry1.json`, `phase3_endpoint_qwen_remaining_load.json`, and `phase3_endpoint_qwen_remaining_plan.json`.
- Cold protocol and prior attempts: `data/results/phase3_endpoint_cold_attempt1.json`, `phase3_endpoint_cold_followup_plan.json`, `phase3_endpoint_cold_retry.json`, `phase3_endpoint_cold_retry2.json`, `phase3_endpoint_cold_retry3.json`, `phase3_endpoint_cold_retry4.json`, and `phase3_endpoint_cold_retry_plan.json`.
- Other research and release records: `data/results/phase3_opensanctions_f1_diagnostic.json` and `data/results/release_model_artifact_manifest.json`.

All shortened JSON names above are in `data/results/`.

## Untracked Atlas documentation

- `docs/week10/DEPLOYED_MEASUREMENT.md`: detailed warm-load table and cold-attempt history.
- `docs/week10/ENDPOINT_CONTRACT.md`: deployment and response contract.
- `docs/week12/DEMO_60S.md`: an outline, not a recorded demo.
- `docs/week12/MMBERT_MODEL_CARD_DRAFT.md` and `docs/week12/QWEN_ADAPTER_CARD_DRAFT.md`: unpublished model-card drafts.
- `docs/week12/RELEASE_PACKAGE.md`: proposed release scope, verified local archives, evidence, and outstanding decisions.
## Added during this session

This inventory and `docs/week9/phase3_opensanctions_f1_diagnostic_20261114.txt` were added locally. The latter preserves the exact historical source hash referenced by the existing F1 diagnostic after the active script was formatted. Any new cold-attempt report should also be reviewed before inclusion in a release. Git-ignored model archives, private data, and credentials are outside this inventory and require separate handling.

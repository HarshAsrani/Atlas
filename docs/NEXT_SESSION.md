# Next session: Phase 3 started, Phase 2 release still open

This checkout is on `next-session-gate3-docs`. The owner pushed the Phase 2 work at `aeaa295` and reports that the model weights are preserved. Phase 3 edits may still be uncommitted. Check `git status` before pulling, cleaning, switching branches, or overwriting an output.

## Read in order

1. [README.md](../README.md) for the current result and [scripts/README.md](../scripts/README.md) for the code map.
2. [GATES.md](GATES.md) for the formal Gate 3 result, then [the supplemental challenger analysis](week7/SUPPLEMENTAL_CHALLENGERS.md) for the separate follow-up.
3. [Phase 3 protocol](week8/PHASE3_PROTOCOL.md), [Week 8 decision brief](week8/DECISION_BRIEF.md), [public-dataset assessment](week8/PUBLIC_DATASET_ASSESSMENT.md), and [D-036](DECISIONS.md#d-036-phase-3-focuses-on-an-audited-stress-test-and-measured-pipeline-tradeoffs-2026-11-05) for the next work. Read [REPRODUCE.md](REPRODUCE.md) and [CHALLENGER_REPRODUCE.md](CHALLENGER_REPRODUCE.md) before running a command.

## State of record

- **Formal Case B / Gate 3:** D-028's three-seed hardened encoder is frozen. Mean attacked recall was **68.4% at 1% FPR** (SD 1.1 points) on the original corrected-high test panel. The 447-row owner-accepted blind audit removed 48 same-entity negatives. The [test manifest](../data/results/test_run_manifest.json) and checksum are intact.
- **Separately frozen supplemental held-out pass:** D-033 scored three five-epoch mmBERT seeds and both Qwen SFT adapters once. The owner reviewed 10 new blind candidates and accepted four additional same-entity labels before the [audit lock](../data/results/supplemental_challengers/audit_lock_manifest.json) and [report](../data/results/supplemental_challengers/test_report.json). On its 2,947-negative corrected-high panel, mmBERT averaged **76.9%** attacked recall (SD 0.9); one- and three-epoch Qwen pipelines reached **86.5%** and **86.3%**. The three-minus-one difference was −0.1 points (paired 95% CI −2.2 to +2.2). The original Gate 3 headline does not change.
- **Phase 3 first check:** `scripts/phase3_shortlist_coverage.py` read saved D-028 dev candidates only and wrote [dev top-five coverage](../data/results/dev_d028_top5_coverage.json): 96.7% of attacked and 99.6% of clean noncollision queries contain the target primary name or strong alias in the top five. This is a retrieval ceiling, not a routed recall result. The same-shortlist zero-shot Qwen dev scores already exist.
- **Week 8 decision aid:** `scripts/phase3_dev_router.py` replays saved aligned dev scores without inference. Its [sweep](../data/results/dev_phase3_router_sweep.json) keeps all D-028 and mmBERT seeds, zero-shot Qwen, and both SFT adapters in view. A 20% D-028/Qwen-three-epoch band yields 82.1% attacked recall with 8.1% illustrative judge share; a 30% band yields 85.0% with 14.7%. These are dev-fitted point estimates, not measured cost or a final policy. See the [decision brief](week8/DECISION_BRIEF.md).
- **First measured router choice:** D-038 selects the 30% D-028/Qwen-three-epoch band and explicit unresolved/manual-review behavior for judge failure. The [dev trace](../data/results/dev_phase3_router_trace.csv) and [manifest](../data/results/dev_phase3_router_trace_manifest.json) replay saved scores and validate the sweep; no live router or timing result exists yet. Both Qwen adapters and mmBERT remain in the comparison plan.
- **Other Phase 2 work:** tokenization, contamination, fragility, one-epoch Qwen LoRA, the [serving smoke](week4/SERVING_SMOKE.md), and the [dev router prototype](week6/ROUTER_PROTOTYPE.md) are complete. The router is not a Gate 4 latency or cost result.
- **Release:** Apache-2.0 code and CC BY 4.0 generated-data terms are recorded in D-035. The [model card](week7/MODEL_CARD.md) and [second results-article draft](week7/RESULTS_BLOG_DRAFT_V2.md) are drafts; no weights, dataset, or article are published. The owner plans to activate Hugging Face PRO when the article is ready.

## Continue with

1. Preserve and review the uncommitted artifacts before committing. The original test pass, API judge, and supplemental test pass are closed; do not rerun their scorers or alter frozen inputs.
2. Finish the Phase 2 release package: decide which exact checkpoints/adapters and benchmark files to publish, archive the Git-ignored weights, and review the article against both locked reports. [Release readiness](week7/RELEASE_READINESS.md) lists the remaining decisions.
3. Complete the [working Phase 3 protocol](week8/PHASE3_PROTOCOL.md) before any new sealed evaluation: lock the public dataset slice and overlap exclusions or document why access makes it infeasible, then build one D-028 router with a decision trace and unresolved fallback and measure matched path latency and cost for D-028, mmBERT, and both Qwen pipelines. The older Week 6 router prototype uses the `encoder_v1` shortlist; the new dev-only D-028 sweep is a decision aid, not a serving implementation. The Week 9 old-test rerun instruction has been superseded; the original test stays closed.

## Reproduction limits

`make check` passes; `make verify` rebuilt the deterministic dev files byte-for-byte on 2026-11-05. The supplemental 80-input freeze verifies. The D-028, mmBERT, and Qwen weight files match their local hashes but are ignored by Git, so a fresh clone cannot rerun inference until those files are archived. Four source hashes in the dev challenger reports do not match the current checkout or recoverable Git history; saved dev scores remain hash-verified. The historical Qwen training base revision is unverified. See [CHALLENGER_REPRODUCE.md](CHALLENGER_REPRODUCE.md).

Do not run `make challengers-report` over the saved dev artifacts: it rewrites their manifests. Reanalyse in a separate copy. Keep `.env` local and never print or commit its contents.

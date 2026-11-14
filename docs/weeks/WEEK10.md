# Week 10 (Days 64-70, 25 h): deploy and demo

| Day | Task | h |
|---|---|---|
| 64-65 | Choose a pinned optimized Qwen serving backend, verify adapter and Yes-minus-No score parity on dev, then deploy the minimal three-layer system on Modal (scale to zero, D-001) | 6 |
| 66 | Demo with a visible decision trace and research-use notice | 4 |
| 67-68 | Warm serial dev timing is complete; measure endpoint cold start and concurrent load for D-028, mmBERT, both D-028+Qwen pipelines, and the router, including throughput, p50/p99, errors, judge share, and cost per 1K | 6 |
| 69 | Archive the exact weights, code revision, and fixed evaluation artifacts for clean-clone reproduction | 4 |
| 69 | Rate limiting and abuse protection on the public URL | 2 |
| 70 | Architecture and deployment docs; **scope freeze (Day 70)** | 2 |
| daily | OSS work | 1 |
| | Buffer | 0 |

**Cut order if slipping:** demo polish; keep the trace visible.

**Concurrency check:** Use the deployed path and a fixed, non-test dev query set at 1, 4, 8, and 16 concurrent clients, stopping before resource exhaustion. Record offered and completed requests/second, queueing and end-to-end p50/p99, timeouts/errors, GPU/CPU memory, autoscaled container count, and cost per 1,000. Measure cold starts separately with scale to zero (D-001). Compare the encoder-only, always-judge, and routed paths on the same load. If Qwen serving moves from the current Transformers scorer to vLLM or an optimized kernel, check Yes-minus-No score and router-decision parity on dev before using the new timings; keep the existing held-out test passes closed. These are simulated load measurements, not observed customer traffic.

The [endpoint load protocol](../week10/LOAD_PROTOCOL.md) now fixes the existing 300-ID dev workload, five comparison paths, error accounting, and cold-start separation before any deployed-path measurement.

The first 300-query L4 report is a reference-runtime baseline because its Transformers image lacks `causal_conv1d`. Do not use its Qwen latency or cost as the final deployment estimate. Prefer testing the existing Qwen3.5/LoRA vLLM serving path first; if its score readout cannot meet the parity check, evaluate a separately pinned Transformers image with a compatible accelerated convolution build. Preserve the first report and publish any optimized result as a new artifact.

The first dev-only vLLM parity job in `scripts/modal_phase3_vllm_parity.py` had one of 300 router-decision disagreements. The separately authorized float32-head retry passed the same strict gate on 300 IDs, but the later BF16 three-start gate failed on multiple borderline decisions. Both reports and judge-stage timings are documented in `docs/week8/LIVE_LATENCY.md`. The full-dev float32-head scores and [local comparison](../../data/results/dev_phase3_router_fp32_comparison.json) are complete: the three-epoch router fitted 84.98% attacked recall and 29/2,933 false alerts at a dev-fitted cutoff of 4.5931, with the D-028 threshold and routing band unchanged. The [fixed repeat plan](../../data/results/phase3_fp32_repeat_plan.json) selected 496 distinct dev IDs for three independent server starts. Its [completed report](../../data/results/phase3_fp32_repeat_report.json) **failed** the zero-decision-flip gate: 5, 5, and 3 changes versus the full-dev trace, with 30, 31, and 29 false alerts respectively. Neither the BF16 nor float32-head vLLM policy is selected for deployment. Choose a stable runtime/policy before measuring endpoint cold starts, concurrency, or cost. Keep the existing held-out tests closed.

**Serving decision, 2026-11-12:** [D-046](../DECISIONS.md#d-046-give-accelerated-transformers-one-bounded-serving-gate-before-a-d-028-fallback-2026-11-12) tested one pinned accelerated Transformers candidate on a fixed 3,704-query dev cohort across three fresh processes. Its [report](../../data/results/phase3_transformers_repeat_report.json) **failed** the predeclared gate: each start changed the same seven decisions versus D-038, and each produced 30/2,933 false alerts against a maximum of 29. The starts agreed exactly with one another, so the new runtime is repeatable on this cohort; it is not parity-compatible with the old cutoff. Build the fallback endpoint with D-028 making active decisions and Qwen clearly marked as shadow output, then measure cold start and concurrent load. A separate unresolved-margin policy remains a diagnostic idea, not a selected cutoff. No endpoint exists yet.

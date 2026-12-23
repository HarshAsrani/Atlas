# Phase 3 endpoint and load contract

**Status, 2026-11-14:** the proxy-authenticated app is deployed. All five paths completed the matched [warm dev measurement](DEPLOYED_MEASUREMENT.md), including both Qwen adapters and the routed band. L4 scheduling delayed separate pool warmups; non-overwriting continuations preserved the completed paths. Cold starts remain incomplete: repeated retries saved two D-028 first responses but no full five-path round. The fixed [load protocol](LOAD_PROTOCOL.md) governs interpretation. The saved [endpoint plan](../../data/results/phase3_endpoint_plan.json) hashes the exact code, model artifacts, list, runtime packages, and 300 dev IDs.

## Service

One Modal POST URL requires proxy authentication. Its `path` selects one of five independent parameterized L4 container pools; each pool loads only the models it needs and scales to zero. The CPU gateway validates `path`, `query` (1–256 characters), `request_id`, and plan SHA before dispatch. No token or query text appears in the report. The GPU image contains the OFAC XML, saved D-028 and mmBERT seed-0 checkpoints, both saved Qwen adapters, pinned Qwen base metadata, endpoint code, and the lock. It contains no test set, OpenSanctions Pairs rows, or audit labels. Local dev names reach the authenticated URL only during the approved load run.

| Path | Models timed | Decision meaning |
|---|---|---|
| `d028` | Full-list D-028 | Active `alert`/`clear` at the saved D-038 encoder cutoff |
| `mmbert_comparison` | Full-list mmBERT | Score-only comparison; no selected active policy |
| `qwen_1epoch_shadow` | D-028 + one-epoch Qwen | D-028 active; Qwen margin diagnostic on every shortlist |
| `qwen_3epoch_shadow` | D-028 + three-epoch Qwen | D-028 active; Qwen margin diagnostic on every shortlist |
| `qwen_3epoch_band_shadow` | D-028 + three-epoch Qwen | D-028 active; Qwen runs only inside the fixed D-038 band |

Qwen's old judge cutoff is not applied to live decisions. The response identifies the path, policy version, unique request and container IDs, encoder score and active cutoff, active status (null for mmBERT comparison), shadow status (`scored`, `not_requested`, or `unresolved`), shadow margin when available, judge request flag, screen/judge/worker/gateway durations, setup duration, peak PyTorch GPU allocation, and a research-use notice. An exception in Qwen produces `shadow_status=unresolved` and leaves the D-028 decision intact. An encoder or worker failure returns an HTTP error and is counted in load results.

The endpoint image uses the pinned accelerated Transformers packages from the completed D-046 repeat, including the SHA-pinned CUDA convolution wheel; NumPy, RapidFuzz, and FastAPI are also version-locked in the endpoint plan. This is a new serving runtime. Before interpreting load, every D-028 active path must match all 300 saved dev decisions with maximum score drift at most `1e-5`; the load client stops and preserves a partial report if that gate fails. Qwen shadow drift is disclosed separately and cannot be used to refit a cutoff. The original and supplemental test passes remain closed.

## Measurement and run order

Run only after reviewing the exact plan and approving the remote upload and GPU use:

```bash
make -f Phase3.mk endpoint-plan              # already locked in this checkout; refuses overwrite
modal deploy scripts/modal_phase3_endpoint.py
make -f Phase3.mk endpoint-demo ENDPOINT_URL=https://...modal.run
make -f Phase3.mk endpoint-load ENDPOINT_URL=https://...modal.run
make -f Phase3.mk endpoint-cold ENDPOINT_URL=https://...modal.run
```

The load client checks local hashes, sends the same ordered 300 dev IDs to every path, warms each pool with the fixed in-band dev query, then runs serial, 1, 4, 8, and 16-client passes separately with no retries. Each complete pass records all 300 attempts, successful end-to-end p50/p99/max, completed throughput, errors, judge share, unresolved shadow count, container IDs, PyTorch GPU peak, and worker RSS peak. A failed request, unresolved shadow judge, or >22 GiB PyTorch allocation stops after the current client batch; an active-score gate failure stops after the serial pass. A pass is also limited to 15 minutes and the whole warm load to two hours. Partial reports retain the exact offered count and stop reason. The cold command waits 150 seconds before each of three rounds, uses that same in-band query so the Qwen band path actually invokes the judge, and checks that each path used three distinct container IDs; report any failure of that condition. The client measures network plus gateway plus worker time; stage timings come from the worker. Queueing is only a residual estimate because Modal does not expose an exact per-request queue clock here.

Use Modal billing for actual cost after the run. The [published rate table](https://modal.com/pricing) lists L4 at $0.000222/s, CPU at $0.0000131/core/s, and memory at $0.00000222/GiB/s. At the requested 2 CPU cores and 16 GiB, one busy GPU worker is about $0.000284/s before idle, gateway, volume, or excess usage. Two GPU containers per path are the cap; only one path is loaded at a time. Report billed usage if available, otherwise label a rate-based estimate and its assumptions. Reweight measured per-cohort times and judge rates for illustrative 0.1%, 1%, and 5% prevalence; none is observed traffic.

Modal documents [proxy authentication](https://modal.com/docs/guide/webhook-proxy-auth), [independent pools for parameterized classes](https://modal.com/docs/guide/parametrized-functions), and [container concurrency](https://modal.com/docs/guide/concurrent-inputs). The five pools preserve path-level cold-start and queue isolation, while the shared CPU gateway keeps one authenticated contract.

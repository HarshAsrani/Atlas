# Week 10 deployed endpoint: matched warm dev measurement

**Status, 2026-11-14:** All five locked paths completed the serial and 1/4/8/16-client warm load on the same 300 dev names. Each of the 25 passes returned 300/300 responses, with zero request errors and no unresolved Qwen shadow result. D-028's active decision had zero flips on every serial preflight. Cold starts are a separate measurement and remain open; this warm comparison alone does not close Gate 5.

The proxy-authenticated app is `atlas-phase3-research-endpoint`, deployment v2, under the [endpoint plan](../../data/results/phase3_endpoint_plan.json) SHA-256 `3a7f566367810e2dbce4f0d373d42f126fc5d6123226d65b28339bff67f94366`. The fixed workload has 100 clean positives, 100 attacked positives, and 100 corrected-high negatives. The original [D-028/mmBERT report](../../data/results/phase3_endpoint_load.json) and [first Qwen capacity attempt](../../data/results/phase3_endpoint_qwen_load.json) remain intact. Separate non-overwriting reports contain the completed [one-epoch Qwen](../../data/results/phase3_endpoint_qwen_load_retry1.json), [three-epoch Qwen](../../data/results/phase3_endpoint_qwen_remaining_load.json), and [three-epoch routed band](../../data/results/phase3_endpoint_qwen_band_load.json) passes. Their SHA-256 values are `9547a12a82e1feab1ac955860a4d41f33d2397c08522faded6dfc11861d31cbf`, `cc268753b9d1e79db9e83a9987f8157e593466293da0ae59b1716918f53c4665`, and `5c9332e5d1e87e8cbe313d5a0b5267f25d0dc316a9e1e0a23fab8ca2410347d3`. The [remaining-path lock](../../data/results/phase3_endpoint_qwen_remaining_plan.json) and [band-only lock](../../data/results/phase3_endpoint_qwen_band_plan.json) hash preceding successful reports and fix each smaller continuation. No deployed source changed. These files contain query IDs and measurements, no query text, labels, or credentials.

The D-028 serial pass matched the saved dev trace on all 300 active decisions. All four paths that return D-028 `alert`/`clear` passed their serial preflight with **zero flips** and maximum absolute score drift about **0.000001**, below the fixed `1e-5` limit. mmBERT is a score-only comparison. Each row below sends the same 300 names once; `serial` and `1` are separate passes. Latency is successful client end-to-end time, including network, gateway, worker, and queue time. All rows had zero errors.

| Path | Clients | Completed / offered | p50 ms | p99 ms | Completed/s | Rate estimate / 1k |
|---|---:|---:|---:|---:|---:|---:|
| D-028 active | serial | 300/300 | 206.2 | 986.9 | 3.97 | $0.0752 |
| D-028 active | 1 | 300/300 | 205.9 | 473.2 | 4.27 | $0.0700 |
| D-028 active | 4 | 300/300 | 336.0 | 525.5 | 8.87 | $0.0337 |
| D-028 active | 8 | 300/300 | 500.1 | 937.8 | 10.31 | $0.0290 |
| D-028 active | 16 | 300/300 | 822.9 | 1516.2 | 11.35 | $0.0263 |
| mmBERT score only | serial | 300/300 | 232.1 | 407.6 | 3.96 | $0.0755 |
| mmBERT score only | 1 | 300/300 | 240.7 | 369.8 | 3.91 | $0.0764 |
| mmBERT score only | 4 | 300/300 | 417.0 | 601.7 | 7.45 | $0.0401 |
| mmBERT score only | 8 | 300/300 | 606.2 | 1019.1 | 8.40 | $0.0356 |
| mmBERT score only | 16 | 300/300 | 970.2 | 1746.0 | 9.43 | $0.0317 |
| Qwen one epoch, always-on shadow | serial | 300/300 | 366.0 | 475.0 | 2.68 | $0.1118 |
| Qwen one epoch, always-on shadow | 1 | 300/300 | 392.5 | 527.0 | 2.57 | $0.1164 |
| Qwen one epoch, always-on shadow | 4 | 300/300 | 612.1 | 1226.6 | 2.53 | $0.2303 |
| Qwen one epoch, always-on shadow | 8 | 300/300 | 781.4 | 1334.7 | 6.30 | $0.0924 |
| Qwen one epoch, always-on shadow | 16 | 300/300 | 1234.9 | 2225.1 | 7.46 | $0.0781 |
| Qwen three epochs, always-on shadow | serial | 300/300 | 511.0 | 903.8 | 1.93 | $0.1553 |
| Qwen three epochs, always-on shadow | 1 | 300/300 | 508.6 | 629.0 | 1.97 | $0.1518 |
| Qwen three epochs, always-on shadow | 4 | 300/300 | 844.3 | 1227.4 | 3.56 | $0.0840 |
| Qwen three epochs, always-on shadow | 8 | 300/300 | 1221.2 | 2053.7 | 4.11 | $0.0728 |
| Qwen three epochs, always-on shadow | 16 | 300/300 | 2087.2 | 3872.3 | 4.37 | $0.0684 |
| Qwen three epochs, 30% band shadow | serial | 300/300 | 500.0 | 716.1 | 2.00 | $0.1493 |
| Qwen three epochs, 30% band shadow | 1 | 300/300 | 506.6 | 652.1 | 2.00 | $0.1499 |
| Qwen three epochs, 30% band shadow | 4 | 300/300 | 615.3 | 1149.0 | 4.93 | $0.0606 |
| Qwen three epochs, 30% band shadow | 8 | 300/300 | 831.2 | 1560.9 | 6.47 | $0.0462 |
| Qwen three epochs, 30% band shadow | 16 | 300/300 | 1279.5 | 2570.4 | 7.46 | $0.0401 |

The band invoked Qwen for **76/300 requests (25.3%)** at each level. Both always-on paths invoked it for all 300. Reweighting the serial cohort to illustrative **0.1%, 1%, and 5% positive prevalence** gives band judge shares of **14.0%, 14.2%, and 14.9%**, respectively; these are assumptions about the query mix, not observed traffic. On the serial passes, mean worker time was 70 ms for D-028, 83 ms for mmBERT, 198 ms for one-epoch Qwen, 186 ms for three-epoch Qwen, and 102 ms for the band. The band reduced worker compute relative to always-on three-epoch Qwen, but its end-to-end serial p50 was only 11 ms lower in these separate load sessions. Network and gateway delay varied between sessions, so that small client difference cannot be attributed entirely to routing. Qwen shadow scores did not govern alerts because the proposed router failed its earlier decision gate.

The rate column is a **busy-window estimate**, not a Modal bill. It assumes each observed L4 worker and CPU gateway is billed for that pass's wall time at published resource rates. It excludes warmup, cold start, idle time, actual billing adjustments, and excess use. D-028, mmBERT, three-epoch Qwen, and the band each used one observed worker per pass; the one-epoch Qwen path used two workers at 4/8/16 clients, contributing to its nonmonotone estimate. Peak PyTorch GPU allocation was about 634 MiB for D-028, 1,588 MiB for mmBERT, and 4,390 MiB for each Qwen path. The fixed balanced dev cohort and one session per path do not establish production latency, production prevalence, or a deployable false-alert rate. The 0.1%, 1%, and 5% reweightings in the serial reports are illustrative assumptions.

L4 scheduling caused earlier warmup client timeouts before the Qwen pools started. The prior partial reports preserve those attempts; subsequent queued warmups succeeded, and the measured passes ran with the same deployed image, fixed input list, and stop rules. The cold attempts used the locked 150-second idle period, fixed dev ID, 145-second client limit, and stop-on-first-failure rule:

| Cold attempt | Path reached | Saved observation | Complete rounds |
|---|---|---|---:|
| [Original](../../data/results/phase3_endpoint_cold_attempt1.json) | D-028 | No score; L4 wait and function timeout | 0 |
| [Retry 1](../../data/results/phase3_endpoint_cold_retry.json) | D-028, mmBERT | D-028 66.9 s; mmBERT `ReadTimeout` at 145.0 s | 0 |
| [Retry 2](../../data/results/phase3_endpoint_cold_retry2.json) | D-028 | HTTP 303 at 116.3 s; no score | 0 |
| [Retry 3](../../data/results/phase3_endpoint_cold_retry3.json) | D-028, mmBERT | D-028 21.7 s; mmBERT HTTP 303 at 119.8 s | 0 |
| [Retry 4](../../data/results/phase3_endpoint_cold_retry4.json) | D-028 | HTTP 303 at 134.7 s; no score | 0 |

The two D-028 first responses used different container IDs. Their reported setup durations were 30.2 and 28.9 seconds, respectively; the latter exceeds its 21.7-second client elapsed time, so setup may have begun before the request. Neither is a verified three-start cold estimate. [Modal documents](https://modal.com/docs/guide/webhook-timeouts) 303 as its Web Function timeout redirect to a result URL; the fixed client did not follow it, and no score returned. Pending worker calls without containers and system logs show L4 scheduling waits for several failures. These are five censored protocol-completion attempts, **zero complete five-path rounds**, not 15 independent cold samples. They do not isolate model startup from scheduling or support cross-path cold latency percentiles. A cancellation request for the last orphaned D-028 call was accepted, but Modal's later call history shows that it still started and succeeded after the client stopped; the runner received no result from it. The original and supplemental held-out test scorers and the 6,000-pair OpenSanctions holdout remain closed.

The [bounded cold follow-up plan](../../data/results/phase3_endpoint_cold_followup_plan.json) scheduled up to three unchanged L4 attempts on November 15 at 02:00, 04:00, and 15:00 Eastern. The local user LaunchAgent was to write separate `retry5`–`retry7` reports; none was present on 2026-12-20. A missed slot is not silently backfilled.

## Cold retry, 2026-12-20

The owner authorized one new attempt using the same deployment, L4 hardware, dev query, 150-second idle, 145-second timeout, and stop-on-first-failure rule. The non-overwriting [attempt report](../../data/results/phase3_endpoint_cold_20261220.json), SHA-256 `90cdaba650742faadb34698dfa780d55afa35fcde7dc9f753c501ca8ccf0140b`, records the first complete five-path round and a partial second round:

| Path | Round 1 client time | Round 2 client time |
|---|---:|---:|
| D-028 | 39.8 s | 35.5 s |
| mmBERT comparison | 64.1 s | 47.6 s |
| Qwen one-epoch shadow | 82.6 s | HTTP 500 after 97.6 s |
| Qwen three-epoch shadow | 69.1 s | Not attempted |
| Qwen three-epoch band shadow | 77.2 s | Not attempted |

The runner stopped at the HTTP 500, leaving **one complete round of the planned three**. Modal app logs show the gateway container was preempted at the 500; the Qwen worker's corresponding inference call later appeared as successful, but no successful response reached the client. This failure does not by itself establish an L4 capacity shortage. The second mmBERT response reported 54.3 seconds of setup against 47.6 seconds of client elapsed time; setup may have begun before the request, so it is not a verified independent cold start despite a different container ID. Round 1 setup times were each below their client elapsed times, but one round cannot establish a three-start distribution or reliable cross-path comparison. Gate 5 remains open. The original and supplemental test scorers and the external holdout were not used.

## Cold retry, 2026-12-22

The owner authorized one additional attempt using the same frozen protocol. Its [partial report](../../data/results/phase3_endpoint_cold_20261222.json), SHA-256 `9215ad731878b515b7938b515a7ae4c6cd60d60d0a1243a741fefb294bfcd0d1`, records first-round successful client responses for D-028 (39.1 s), mmBERT (55.0 s), one-epoch Qwen (94.9 s), and three-epoch Qwen (95.4 s). The three-epoch routed-band request then returned a client `ReadError` after 25.1 seconds without an HTTP status; the runner stopped, so this attempt completed **zero** five-path rounds.

The recent Modal app logs showed no corresponding error or preemption, and the recent app-function call history showed the four successful requests but no fifth request. The available evidence does not distinguish a client/network interruption from a failure before the app handled the request, and does not establish an L4 capacity shortage. Do not treat the four successful timings as a full five-path round or combine them into the frozen three-round comparison. The previous December 20 attempt remains the only completed five-path round; Gate 5 stays open.

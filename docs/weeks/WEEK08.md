# Week 8 (Days 50-56, 30 h): three-layer system and router ablation

| Day | Task | h |
|---|---|---|
| 50-52 | Three-layer routing (encoder -> judge) with minimal observability: decision trace (which layer decided), prediction log, latency per path | 10 |
| 53-54 | **Router ablation:** encoder-only, judge-only, routed; cost/recall Pareto; alerts per 10,000 screened | 10 |
| 55 | Error handling, fallbacks, local end-to-end tests (clean and adversarial input) | 4 |
| 56 | **OSS decision (Day 56):** a validated, reproducible candidate -> proceed; otherwise switch to the written investigation. Plus OSS time | 3 |
| | Gate 4 prep | 3 |

**Public hook:** router Pareto figure.
**Cut order if slipping:** observability stays minimal (trace + log); never cut the router ablation.

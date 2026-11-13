# Week 8 (Days 50-56, 30 h): lock the system question, then build one router

| Day | Task | h |
|---|---|---|
| 50 | Preserve the Phase 2 artifacts; complete the [Phase 3 protocol](../week8/PHASE3_PROTOCOL.md), including the local prior-work matcher feasibility check and new-data choices before any new evaluation | 4 |
| 51 | Measure saved D-028 top-five dev coverage and check the existing same-shortlist zero-shot/SFT score alignment | 3 |
| 52-54 | Build one minimal encoder-to-judge router with a decision trace, prediction log, fallback, and local end-to-end checks | 11 |
| 54-55 | Dev-only matched ablation: three D-028 and mmBERT seeds, both Qwen adapters and zero-shot control, selected router; false alerts, attack breakdown, judge share, and cost inputs | 8 |
| 56 | **OSS decision:** a validated, reproducible candidate -> proceed; otherwise write the investigation | 3 |
| | Gate 4 prep | 1 |

**Public hook:** shortlist-ceiling and router Pareto figures, clearly labeled dev-only until independently validated.
**Cut order if slipping:** keep the protocol, matched ablation, and trace; move demo polish and optional prior-work integration to a later week. The original test set stays closed.

The [decision brief](../week8/DECISION_BRIEF.md) gives the current saved-dev tradeoffs and the reporting contract. D-028 supplies the router shortlist; mmBERT and both Qwen adapters remain visible as separate comparators through Weeks 8–10.

**Live timing completed, 2026-11-05:** The [L4 dev-only report](../week8/LIVE_LATENCY.md) compares all five planned paths on 300 matched queries. The provisional router is now connected to live inference and measured; independent cold-start/network timing remains open. The pinned OpenSanctions [public name-scorer fixture](../../data/results/phase3_ofac_fixture.json) subsequently passed locally, but that scorer has not yet been measured on Atlas dev shortlists.

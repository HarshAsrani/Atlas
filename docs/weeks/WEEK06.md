# Week 6 (Days 36-42, 28 h): optional GRPO, router prototype, write-up #1

| Day | Task | h |
|---|---|---|
| 36-40 | **Optional GRPO** (Case A only): class-balanced reward, KL tuning, anti-hacking diagnostics, one run capped at 4 h wall. **Kill on Day 40** unless clearly working; document the failure mode | 8 |
| 38 | **Router prototype** with a dev-set confidence threshold: share of traffic reaching the judge, blended cost per 1K, tail latency | 6 |
| 39 | **Reweighting protocol:** training prior vs deployment prior; threshold on dev; precision at stated prevalence; alerts per 10,000 screened | 3 |
| 40-42 | **Write-up #1** (README + blog): eval design, entity split, negatives panel, baselines, tokenization, contamination, Pareto. Plus a 'lessons from running it' section (2 h) | 8 |
| daily | OSS ramp-up | 3 |

**Public hook:** README + blog #1 (eval rigor).
**Cut order if slipping:** GRPO is the first thing cut (also drops the 8 h).

## Router prototype and reweighting protocol (2026-11-03)

The dev-only replay is in [ROUTER_PROTOTYPE.md](../week6/ROUTER_PROTOTYPE.md); its reproducible
analysis is `scripts/router_prototype.py` and `data/results/dev_router_prototype.json`. The
prevalence and reporting rules are in [REWEIGHTING_PROTOCOL.md](../week6/REWEIGHTING_PROTOCOL.md).
The sweep shows a candidate recall/load trade-off, but selects no production policy. Its judge
scores use the `encoder_v1` shortlist; the hardened-encoder Gate 4 router still needs matching
candidate scores and measured path cost/latency.

## Write-up #1 status (2026-11-03)

The updated repository overview is [README.md](../../README.md), and the unpublished evaluation-design
post is [README_BLOG_DRAFT.md](../week6/README_BLOG_DRAFT.md). Both are drafts for review; verify
publishing eligibility and settle licensing before release. The draft keeps the tokenization,
contamination, and router findings within their stated dev-only limits.

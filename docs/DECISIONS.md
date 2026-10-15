# Atlas — Decision Log

Lightweight ADR log. Status: **Open** / **Decided**.

## D-001: Latency SLO vs LLM-judge cold starts
**Status:** Open
**Context:** The plan targets <500ms p99 for a three-layer system that includes a 1–3B LLM judge on Modal. Cold starts can take many seconds, and keeping a GPU container warm consumes the $500 budget.
**Options:**
1. **Encoder-fast-path SLO:** p99 <500ms applies to decisions resolved by the encoder; judge-path latency gets its own looser target, both reported honestly.
2. **Warm container:** `min_containers=1` for the whole system; budget idle GPU cost explicitly.
**Decide by:** before Gate 4 (Week 9); estimate costs in Week 1 from the Modal smoke test.

## D-002: Data sources
**Status:** Decided
Public sanctions lists as seeds + programmatic perturbations + 50-pair hand-reviewed gold slice. Record terms of use in the datasheet.

## D-003: Documentation format
**Status:** Decided
Markdown in `/docs`, version-controlled with the code.

## D-004: Timeline wording in Goal 1
**Status:** Open
Goal 1 states "within 14 weeks" while Objective 1.3 targets Week 16. Confirm whether the goal should read 16 weeks.

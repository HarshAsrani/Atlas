# Week 4 (Days 22-28, 30 h): branch by case; first public hooks

**Goal:** act on Gate 2, and produce the first shareable findings.

| Day | Task | h |
|---|---|---|
| 22 | Gate 2 write-up (2 h); choose platform for blog (D-010) | 2 |
| 22-23 | **Tokenization study:** ~500 names across 6-8 scripts plus homoglyph and zero-width variants; Qwen and encoder tokenizers; tokens per name, fragmentation, unknown/byte-fallback rate; correlate with per-attack recall drops; test NFKC + zero-width strip + confusable fold. CPU only | 4 |
| 24-25 | **Contamination probe:** ~300 fictional entities recombined from real name tokens (this keeps the name distribution); same pipeline on real vs recombined; compare frontier and teacher recall; a real-minus-recombined gap above 5 points is a flag, not proof | 5 |
| 26 | **Serving smoke test (complete 2026-11-04):** Qwen3.5-2B + LoRA on Modal/vLLM; Unicode prompts and per-path timings ([results](../week4/SERVING_SMOKE.md)) | 4 |
| daily | OSS ramp-up: read the serving path, keep a friction notes file | 3 |
| 27-28 | **Case A:** freeze the encoder (hash); out-of-fold band by entity; rationale feature function (pair-only); build ~5,000 examples from train seeds (3 attacks held out); teacher traces on the band (predict first, 4 samples, majority, at most 80 tokens). **Case B:** encoder hardening data (hard negative mining, normalization, attack-augmented training excluding held-out attacks) | 12 |

**Public hook:** tokenization figure.
**Cut order if slipping:** contamination probe to Week 5; teacher traces to Week 5.

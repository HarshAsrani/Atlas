# Week 1 / Gate 1 Checklist

Legend: ✅ done in repo · 🤖 Claude can build · 👤 **YOU** (needs your accounts, judgment, or outside data)

| # | Task (plan hours) | Owner | Status |
|---|---|---|---|
| 1 | Create Modal account, set billing cap (1h) | 👤 **YOU** | ✅ $30 cap |
| 2 | vLLM-on-Modal app (3h) | 🤖 | ✅ `src/atlas/serving/modal_app.py`; ✅ deployed |
| 3 | Verify endpoint <2s (1h) | 🤖 | ✅ `scripts/smoke_test.py`; ✅ PASS (see evidence) |
| 4 | Fork vLLM / HF transformers, read contributing guide (4h) | 👤 **YOU** | ⏳ **TO-DO: OSS research** |
| 5 | Pick 1 of 3 OSS candidates (1h). Worksheet: [OSS_TARGETS.md](OSS_TARGETS.md) | 👤 **YOU** (needs live issue tracker) | ⏳ **TO-DO: OSS research** |
| 6 | Repo + README skeleton, 5 deliverable sections (4h) | 🤖 | ✅ |
| 7 | eval / training / data directories (1h) | 🤖 | ✅ |
| 8 | CI skeleton: lint, test, format (2h) | 🤖 | ✅ `.github/workflows/ci.yml` ✅ green on GitHub |
| 9 | End-to-end smoke test (1h) | 🤖/👤 | ✅ |

## Gate 1 evidence (fill in)

- [x] Modal billing cap set to $30 (free credits). See D-005: plan assumed $500
- [x] Smoke test output: cold/warm-up 189.48s, timed 0.31s -> 'Yes.', PASS (2026-10-15)
- [x] CI green on commit 148a8dd (run 9)
- [ ] OSS target chosen: ____  *(open: only remaining Gate 1 item, plus billing cap confirmation)*

## Known risks to verify on first deploy

- `vllm==0.8.5` works on Modal only with `transformers<5` (pinned). First deploy verified by smoke test.
- `L4` GPU choice and `scaledown_window=120` are cost defaults. Check the Modal dashboard after the first run to estimate $/hour and fill in the cost model for D-001.
- Qwen2.5-1.5B-Instruct downloads from Hugging Face on first start (cached in a Modal volume afterwards).

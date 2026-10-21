# Week 1 / Gate 1 Checklist

Legend: ✅ done in repo · 🤖 Claude can build · 👤 **YOU** (needs your accounts, judgment, or outside data)

| # | Task (plan hours) | Owner | Status |
|---|---|---|---|
| 1 | Create Modal account, set billing cap (1h) | 👤 **YOU** | ☐ |
| 2 | vLLM-on-Modal app (3h) | 🤖 | ✅ `src/atlas/serving/modal_app.py`; 👤 **YOU** run `modal setup` + `make deploy` |
| 3 | Verify endpoint <2s (1h) | 🤖 | ✅ `scripts/smoke_test.py`; 👤 **YOU** run it against your URL, paste output into Gate 1 evidence below |
| 4 | Fork vLLM / HF transformers, read contributing guide (4h) | 👤 **YOU** | ☐ |
| 5 | Pick 1 of 3 OSS candidates (1h). Worksheet: [OSS_TARGETS.md](OSS_TARGETS.md) | 👤 **YOU** (needs live issue tracker) | ☐ |
| 6 | Repo + README skeleton, 5 deliverable sections (4h) | 🤖 | ✅ |
| 7 | eval / training / data directories (1h) | 🤖 | ✅ |
| 8 | CI skeleton: lint, test, format (2h) | 🤖 | ✅ `.github/workflows/ci.yml` (confirm green on GitHub after push) |
| 9 | End-to-end smoke test (1h) | 🤖/👤 | ☐ run after steps 2-3 |

## Gate 1 evidence (fill in)

- [ ] Modal billing cap set to $___ (≤ $500). Owner (Day 10): no billing evidence recorded yet
- [x] Smoke test run (owner, Day 10). Output numbers not recorded in this repo
- [ ] CI green on commit ____
- [ ] OSS target chosen: not yet (owner, Day 10)

## Known risks to verify on first deploy

- `vllm==0.8.5` and `modal>=0.73` pins are unverified; adjust if the build fails.
- `L4` GPU choice and `scaledown_window=120` are cost defaults. Check the Modal dashboard after the first run to estimate $/hour and fill in the cost model for D-001.
- Qwen2.5-1.5B-Instruct downloads from Hugging Face on first start (cached in a Modal volume afterwards).

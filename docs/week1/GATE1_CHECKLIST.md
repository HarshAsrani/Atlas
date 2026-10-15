# Week 1 / Gate 1 Checklist

Legend: ✅ done in repo · 🤖 Claude can build · 👤 **YOU** (needs your accounts, judgment, or outside data)

| # | Task (plan hours) | Owner | Status |
|---|---|---|---|
| 1 | Read the employer's outside-activities policy (2h) | 👤 **YOU** | ☐ |
| 2 | Email compliance, save written reply (1h). Draft: [COMPLIANCE_EMAIL.md](COMPLIANCE_EMAIL.md) | 👤 **YOU** (send + save reply) | ☐ |
| 3 | Create Modal account, set billing cap (1h) | 👤 **YOU** | ☐ |
| 4 | vLLM-on-Modal app (3h) | 🤖 | ✅ `src/atlas/serving/modal_app.py`; 👤 **YOU** run `modal setup` + `make deploy` |
| 5 | Verify endpoint <2s (1h) | 🤖 | ✅ `scripts/smoke_test.py`; 👤 **YOU** run it against your URL, paste output into Gate 1 evidence below |
| 6 | Fork vLLM / HF transformers, read contributing guide (4h) | 👤 **YOU** | ☐ |
| 7 | Pick 1 of 3 OSS candidates (1h). Worksheet: [OSS_TARGETS.md](OSS_TARGETS.md) | 👤 **YOU** (needs live issue tracker) | ☐ |
| 8 | Repo + README skeleton, 5 deliverable sections (4h) | 🤖 | ✅ |
| 9 | eval / training / data directories (1h) | 🤖 | ✅ |
| 10 | CI skeleton: lint, test, format (2h) | 🤖 | ✅ `.github/workflows/ci.yml` (confirm green on GitHub after push) |
| 11 | End-to-end smoke test (1h) | 🤖/👤 | ☐ run after step 4-5 |

## Gate 1 evidence (fill in)

- [ ] Written clearance saved (date: ____, stored privately; **do not commit it**)
- [ ] Modal billing cap set to $___ (≤ $500)
- [ ] Smoke test output: cold/warm-up ___s, timed ___s, PASS
- [ ] CI green on commit ____
- [ ] OSS target chosen: ____

## Known risks to verify on first deploy

- `vllm==0.8.5` and `modal>=0.73` pins are unverified; adjust if the build fails.
- `L4` GPU choice and `scaledown_window=120` are cost defaults. Check the Modal dashboard after the first run to estimate $/hour and fill in the cost model for D-001.
- Qwen2.5-1.5B-Instruct downloads from Hugging Face on first start (cached in a Modal volume afterwards).

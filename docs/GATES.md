# Atlas — Phase Gates

Gates are **go / pivot** checkpoints. Thresholds below are **proposed defaults**; tune them when real numbers exist and log any change in [DECISIONS.md](DECISIONS.md). Every metric uses bootstrap 95% CIs.

Gate timing tolerance: ±2 days (Objective 3.1).

| Gate | End of | Pass criteria (proposed) | If it fails (pivot) |
|---|---|---|---|
| **1: Setup** | Wk 1 | Written outside-activities clearance saved · Modal endpoint serves a 1B model, <2s response · Billing cap set · Repo skeleton + CI green · OSS target chosen (3 candidates considered) | No clearance → **stop, do not publish** until resolved. Other items slip ≤2 days; otherwise cut scope per Out-of-scope list |
| **2: Eval + baselines** | Wk 3 | 700 pairs across 6 categories, datasheet complete (sources, dates, terms, generation scripts) · 50-pair gold slice reviewed · 12 attacker strategies implemented and unit-tested · 3 baselines scored with CIs · Eval reproducible with one command | Ship 500 pairs + fewer strategies (≥8); document the gap |
| **3: Model** | Wk 7 | SFT model beats best baseline on F1 with non-overlapping or clearly separated CIs · Full vs LoRA ablation reported · GRPO run done **or** explicitly dropped (40h cap respected) · Adversarial re-eval run | GRPO fails/overruns → ship SFT only and write a postmortem. SFT underperforms → ship eval suite + baselines as the main contribution |
| **4: System + adv. eval** | Wk 9 | Three-layer system end-to-end · Decision traces + prediction logs + latency metrics emitted · Per-strategy degradation table for all 12 strategies · Latency measured per D-001 (encoder path, judge path, cold start reported separately) · Cost per 1K decisions computed | Route more traffic to the encoder path; shrink the judge; report honest degradation |
| **5: Deploy + OSS** | Wk 11 | Public Modal URL live and stable · Latency/cost within budget · OSS PR submitted with tests/docs, merged **or** in active review (maintainer engaged) | PR stalls → keep it open, add a second small contribution, describe the status honestly in the write-up |
| **6: Ship** | Wk 12 | Design doc (1,500–2,000 words) · ≤60s demo video · README headline claim filled with real numbers · Applications submitted to all five | Submit with what exists; late polish does not block applications |

## Cross-cutting checks (every gate)
- GPU spend to date vs. the $500 cap
- CI green; coverage ≥80% on core modules
- No proprietary data, models, or naming patterns anywhere in the repo or docs
- Claims in docs match the numbers in the latest eval run

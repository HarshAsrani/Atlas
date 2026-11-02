# Next session: Gate 3 analysis and reporting

Start from the latest `main` and work on a fresh branch. This handoff was prepared on `next-session-gate3-docs`, based on the audit-lock commit `93818ef`.

Read, in order: `CLAUDE.md` (auto-loaded), this file, [GATE3_TEST_PANEL_AUDIT.md](GATE3_TEST_PANEL_AUDIT.md), `data/results/test_run_manifest.json`, [DECISIONS.md](DECISIONS.md) (D-027 to D-029), [GATES.md](GATES.md), [REPRODUCE.md](REPRODUCE.md), and [CODE_STATUS.md](CODE_STATUS.md). `REPRODUCE.md` still says the test set is unscored; that statement is stale and must be corrected in the Gate 3 results commit.

## First commands

```sh
git pull --ff-only origin main
git lfs pull
source .venv/bin/activate                 # create it first if this checkout has none
python -m pip install -e ".[dev,analysis]"
make check
make verify                               # optional CPU provenance check; about 15 minutes
```

`make verify` rebuilds only deterministic **dev** artifacts into `/tmp`; it does not touch test data or scores. No GPU, Modal, or OpenAI credentials are needed for this session.

## State of record

| Item | Status |
|---|---|
| Gate 2 | **Case B**: harden the encoder; report the judges as comparators/negative-result ablations. |
| Final configuration (D-028) | Frozen: A2 training recipe plus whole-list token-set fusion at `w=0.25`, three seeds. Dev attacked recall at 1% FPR: **69.65% mean, sd 0.77, range 68.9--70.4**. |
| Test inputs | Built once, including `data/pairs/test_attacked.csv`. Do not rebuild or overwrite them. |
| Test scoring | Complete and frozen. The manifest records hashes for all 18 score files, the Qwen environment, candidates, and audit artifacts. Do not rerun any scorer. |
| API judge (D-029) | Complete: one raw `gpt-6-luna`, `k=5` pass. The manifest records 52,820 calls and an estimated cost of `$1.194282`. No normalized or fresh API run is authorized. |
| Test-panel audit | Complete and locked in `93818ef`: pool of 447 rows; 48 labelled Yes and 399 No; all labels high confidence. The owner accepted complete blind-sheet review. |
| Test metrics / Gate 3 report | **Not yet computed.** This is the next task; the frozen scores may now be analysed repeatedly. |

The audit record is [test_run_manifest.json](../data/results/test_run_manifest.json); its current SHA-256 is in [test_run_manifest.sha256](../data/results/test_run_manifest.sha256). Preserve it, the blind sheet, key, labels, and all score files.

## Do next: deterministic Gate 3 analysis

Run these commands from the repo root, in this order. They read frozen scores and fixed labels; none performs test scoring or changes a model.

```sh
# Baseline/comparator tables on the original and corrected-high test panels.
python scripts/report_baselines.py --tag test --boot 2000
python scripts/report_baselines.py --tag test --boot 2000 \
  --panel-labels data/audit/test_panel_labels.csv --drop high

# Final three-seed system: compare every frozen seed with encoder_v1, then report mean/sd/range.
# `selected` in the generic comparison output is a dev-only field: do not select a test seed.
python scripts/compare_arms.py --tag test --boot 2000 \
  --baseline encoder_norm \
  --arms f0w25_norm,f1w25_norm,f2w25_norm \
  --panel-labels data/audit/test_panel_labels.csv \
  --out-name final_compare
python scripts/seed_summary.py --tag test --compare-name final_compare

# Operating-point table, including the API judge at its reachable operating points.
python scripts/fpr_table.py --tag test \
  --systems jw_norm,encoder_norm,f0w25_norm,f1w25_norm,f2w25_norm,qwen35_2b,gpt6_luna \
  --panel-labels data/audit/test_panel_labels.csv
```

Expected new result artifacts:

- `data/results/test_baselines.json`
- `data/results/test_baselines_corrected_high.json`
- `data/results/test_final_compare.json`
- `data/results/test_final_summary.json`

`report_baselines.py` intentionally reports the listed baselines/comparators, not the fused final-seed systems. `compare_arms.py` plus `seed_summary.py` is the frozen final-system path. The Gate 3 headline is the **mean across `f0w25_norm`, `f1w25_norm`, and `f2w25_norm`, with sd and range**—never the best seed.

## Interpret and write the Gate 3 result

Before editing any narrative, record these from the generated files:

1. Original-panel and corrected-high-panel results for Jaro-Winkler, `encoder_v1`, Qwen, and the API judge.
2. Per-seed and mean/sd/range results for the final fused encoder.
3. Clean recall, attacked pooled recall, every attack's recall, and the held-out-attack versus trained-attack gap for the final configuration.
4. The API judge only at its actually reachable FPR (expected around 10--11% from dev); it is **not** a 1%-FPR result because its vote-share score is coarse.
5. The audit provenance sentence: the panel was pooled from final frozen scores; the owner accepted the complete blind-sheet review; 48 of 447 pooled rows were relabelled Yes; results are shown on both the original and corrected panel.

Do not tune a threshold, fusion weight, preprocessing rule, prompt, shortlist, attack mix, or system list after seeing these results. A different choice requires a new `DECISIONS.md` entry and is not part of Gate 3.

Then update the Gate 3 result block in `docs/GATES.md`, the test-state and results sections of `docs/REPRODUCE.md`, and `docs/DECISIONS.md` only if an actual new decision is needed. Add a concise Gate 3 result note to the most appropriate weekly/final-run document. Commit the result JSON files and documentation together; the frozen score/audit files must not change.

## After Gate 3

1. Write the first public-results draft: the hardened encoder, three-seed result, adversarial breakdown, audit provenance, and the Qwen/API judge limitations. Do not lead with the API judge.
2. Prepare a model card for the hardened encoder. Keep the frozen weights durable and hash-verified; they are git-ignored and must never be retrained in place.
3. Begin Gate 4 planning only after the Gate 3 results are written: the three-layer serving path, decision traces, latency/cost measurement, and router ablation remain future work.

## Rules that bite

- Test scoring has happened exactly once; analysis is allowed, re-scoring is not.
- The final system is D-028's three frozen seeds plus `w=0.25` fusion. No test-driven selection.
- Never use `--fresh` for the API judge; do not call Modal or the API in this session.
- Keep `.env` local and never print or commit its contents.
- The untracked `models/enc_*` folders contain valuable local weights. Do not delete, move, or overwrite them while cleaning the worktree.

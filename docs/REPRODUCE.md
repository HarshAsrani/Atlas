# Reproduce everything (Days 1-21, dev set)

One page, in order. Every command is run from the repo root. "Deterministic" means the output is byte-identical on rerun (same XML, same seed); "GPU/API" steps depend on hardware or a remote model, so their committed outputs are the record and a rerun is close but not guaranteed identical.

Rules that apply to every step: the test set is built once and scored once (D-007); nothing here tunes on the test set or the gold slice; seeds come from `atlas.seeds.rng_for(seed, entry_id, category)`; never print or commit `.env` or `OPENAI_API_KEY`.

## 0. Setup

```
git lfs pull                                  # data/raw/treasury/sdn_enhanced.xml is Git LFS (110 MB)
pip install -e ".[dev,analysis]"              # CPU steps; add ",encoder" to train or score the encoder
cp -n .env.example .env                      # optional: fill in API and Modal credentials for those steps
make check                                    # ruff + pytest
make verify                                   # rebuilds steps 1, 2 and 5 (CPU, about 15 minutes; token-set scoring dominates) and compares with the committed files
```

**Dependencies.** Every import in `src/`, `scripts/` and `tests/` is covered by `pyproject.toml`: core (`httpx`, `rapidfuzz`, `python-dotenv`), `dev`, `serve` (`modal`), `analysis` (`unidecode`), `encoder` (`torch`, `transformers`, `tqdm`; `make install-encoder`). Nothing is installed by hand. The GPU steps ran with torch 2.14.1 and transformers 5.20.2 (recorded in `models/encoder_v1/train_log.json`; the Modal image in `scripts/modal_judge.py` pins its own list), so the `encoder` extra pins those. **Known gap:** the Qwen scores were made on Modal, whose image (`scripts/modal_judge.py`) pins `transformers==5.20.2` but not `torch`, and the torch version was not recorded for those runs. `score_judge.py` now writes `<tag>_judge_<name>_env.json` (torch, transformers, device) for every new run; the existing Qwen scores have none. Python 3.12 in CI and Modal; the CPU steps also ran on 3.13.

`make verify` is the one-command proof that the deterministic half reproduces. It writes to `/tmp/atlas_verify` and never touches `data/`.

## 1. The pipeline, step by step

| # | Step | Command | Writes | Kind |
|---|---|---|---|---|
| 1 | Entity split (D-007) | `python scripts/make_split.py --seed 0` | `data/splits/split_v1.csv` | deterministic |
| 2 | Dev pairs, full size (D-014) | `make pairs` = `make_pairs.py --split dev --recall 700 --panel 3000 --tag dev`, then `make_attacked.py --tag dev` | `data/pairs/dev_{recall,panel,weak,ambiguous,attacked}.csv`, manifests | deterministic |
| 3 | Test pairs, **once** | `python scripts/make_pairs.py --split test --recall 700 --panel 3000 --tag test` | `data/pairs/test_*.csv` | deterministic; built, **not scored**; the script refuses to overwrite |
| 4 | Encoder training triplets (train seeds only) | `python scripts/make_train_pairs.py` | `data/train/encoder_triplets.csv` | deterministic |
| 5 | Baseline 0: Jaro-Winkler and token-set, raw and normalized | `python scripts/score_systems.py --tag dev --systems jw,jw_norm,tokenset,tokenset_norm` | `data/results/dev_scores_{jw,jw_norm,tokenset,tokenset_norm}.csv` | deterministic |
| 6 | Baseline 1: train the encoder, then score it | `python scripts/train_encoder.py --half --out models/encoder_v1`, then `python scripts/score_systems.py --tag dev --systems "" --encoder models/encoder_v1` | `models/encoder_v1/` (not in git), `dev_scores_encoder{,_norm}.csv` | GPU (Apple MPS); see [TRAIN_ENCODER.md](TRAIN_ENCODER.md) |
| 7 | Shortlist (top 5 listed names per query) for the judges | `python scripts/make_candidates.py --encoder models/encoder_v1 --k 5` | `data/results/dev_candidates.csv` | GPU; both judges read this file, so it is committed |
| 8 | Baseline 2: Qwen3.5-2B zero-shot judge, raw then normalized | `modal run scripts/modal_judge.py --fresh`, then `modal run scripts/modal_judge.py --normalize --fresh` (Mac alternative: `score_judge.py`; do not mix machines in one file) | `dev_judge_qwen35_2b{,_norm}_pairs.csv`, `dev_scores_qwen35_2b{,_norm}.csv` | GPU; score = logit(Yes) minus logit(No), fp32 readout (D-021); [RUN_JUDGE.md](RUN_JUDGE.md) |
| 9 | Baseline 3: OpenAI judge `gpt-6-luna`, vote share of k=5 (D-018, D-022) | `python scripts/score_api_judge.py`, then the same with `--normalize` (key loaded from `.env`) | `dev_judge_gpt6_luna{,_norm}_pairs.csv`, `_cost.json`, `dev_scores_gpt6_luna{,_norm}.csv` | API; about 0.5 USD for a full run at the list price; resumable (rerun the same command), `--fresh` restarts |
| 10 | Judge sanity controls | `python scripts/judge_sanity.py` (key loaded from `.env`) | `data/results/dev_judge_sanity.csv` | API |
| 11 | Baseline report, original panel | `python scripts/report_baselines.py` | `dev_baselines.json` | deterministic (bootstrap is seeded) |
| 12 | Negatives-panel audit (D-023), see section 2 | | `data/audit/*` | labels are human/model judgements: committed, not regenerated |
| 13 | Baseline report, corrected panel | `python scripts/report_baselines.py --panel-labels data/audit/dev_panel_labels.csv --drop high` (and `--drop all`) | `dev_baselines_corrected_{high,all}.json` | deterministic |
| 14 | Power check for the Gate 2 comparison (D-008) | `python scripts/power_check.py --tag dev --systems encoder_norm,qwen35_2b --n-pos 700 --n-neg 2933 --panel-labels data/audit/dev_panel_labels.csv` (same with `gpt6_luna`) | `data/pairs/dev_power_encoder_norm_{qwen35_2b,gpt6_luna}_corrected_high.json` | deterministic; result T = 7 points |
| 15 | Gate 2 paired comparison (D-024) | `python scripts/gate2_compare.py --tag dev --panel-labels data/audit/dev_panel_labels.csv --mde 7` | `dev_gate2_compare.json` | deterministic; **Case B** |
| 16 | Side tables quoted in the docs | `python scripts/audit_estimate.py`; `python scripts/fpr_table.py --panel-labels data/audit/dev_panel_labels.csv` | stdout only | deterministic |

`make report`, `make gate2` and `make tables` run steps 11 and 13, 15, and 16 from the committed score files (no GPU, no key). The bootstrap in step 11 takes several minutes per run.

**Week 4 (dev and train seeds only):**

| Step | Command | Writes | Kind |
|---|---|---|---|
| Contamination probe (D-025): real vs fictional names, 17,016 pairs | `python scripts/contamination_probe.py` (key loaded from `.env`; resumes from the votes file; about 25 minutes, 0.4 USD) | `data/results/dev_contamination{,_pairs}.csv/.json`, `_votes.jsonl` | API. Result: no flag (-0.25 points, CI -0.65 to +0.12) |
| Tokenization study | `python scripts/tokenization_study.py` on the Mac, see [RUN_TOKENIZATION.md](RUN_TOKENIZATION.md) (the sandbox cannot download the tokenizer files) | `data/results/tokenization.json` | CPU; run by the owner on the Mac; results in [week4/TOKENIZATION.md](week4/TOKENIZATION.md) |
| Encoder hardening arms (D-027) | `make_train_pairs.py --mine-from ...`, `train_encoder.py`, `score_systems.py --encoder-name`, `compare_arms.py`; exact commands in [week4/HARDENING.md](week4/HARDENING.md) | `data/train/triplets_a*.csv`, `models/enc_a*/train_log.json`, `dev_scores_enc_a*.csv`, `dev_hardening_compare.json` | Mac GPU; run 2026-10-28: A2 selected, +11.7 points over `encoder_norm` (D-027 result note) |
| Final configuration, 3 seeds (D-028) | `make final` ([week4/FINAL_RUN.md](week4/FINAL_RUN.md)): A2 recipe + fusion w = 0.25 (`score_fusion.py`), then `compare_arms.py` and `seed_summary.py` | `data/train/triplets_f*.csv`, `models/enc_f*/train_log.json`, `dev_scores_f*w25_norm.csv`, `dev_final_summary.json` (the freeze record) | Mac GPU; run 2026-10-29: mean 69.65% attacked recall at 1% FPR (sd 0.77, 3 seeds); frozen |

Diagnostics that are not in the gate: `seed_audit.py`, `perturb_coverage.py`, `native_script_check.py` (data checks, results in `data/README.md` and `docs/week2/`), `probe_judge.py` and `profile_judge.py` (judge prompt and speed), `make_gold.py` and `gold_report.py` (the 50-pair gold slice on the **test** set: made once, a diagnostic, never used for tuning).

## 2. The panel audit (D-023), in the order it happened

The negatives panel is "negative by construction", so some negatives are near-spellings of listed names. The audit finds them without using the test set.

| Step | What | Command / file |
|---|---|---|
| a | 30 negatives the OpenAI judge answered Yes to 5 of 5 times; labelled by the owner | `data/audit/dev_audit_blind.csv` (sheet), `dev_audit_labels.csv` (labels), `dev_audit_key.csv` (panel kind and vote share). Drawn by an inline snippet before the script existed: the files are the record |
| b | 200 more, half judge-5/5, half other, stratified by panel kind, excluding step a | `python scripts/make_audit_sample.py --n 200 --prefix B --exclude-key data/audit/dev_audit_key.csv --key-out data/audit/dev_audit200_key.csv` -> `dev_audit200_blind.csv`; labels in `dev_audit200_labels.csv` |
| c | Contamination estimate: about 235 of 2,997 non-collision negatives (7.8%) | `python scripts/audit_estimate.py` (prints 4.7-11.5%; D-023 quotes 4.6-11.6% from an earlier bootstrap draw, same point estimate) |
| d | Pooled review: every negative at or above the 1%-FPR threshold of any headline system, not labelled before | `python scripts/make_pool_review.py --labelled-key data/audit/dev_audit_key.csv data/audit/dev_audit200_key.csv --key-out data/audit/dev_pool_key.csv` -> `dev_pool_review_blind.csv` (323 rows) |
| e | All labels merged, one row per negative | `data/audit/dev_panel_labels.csv` (553 rows: `name_id, same_entity, confidence, source, reason`) |

**Provenance of the labels (say this wherever they are used):** the first 30 are the owner's; the others are model drafts. The `source` column says which were accepted by the owner and which were not reviewed. They are not independent human labels and no second labeller exists. The review sheets are blind (no kind, no score); the keys are in the repo for replication only after labelling.

**Panels.** `dropped_negatives` (`src/atlas/evalio.py`) turns the labels into the three panels every report uses: `none` (original, 3,000 minus collisions = 2,997), `high` (drop `same_entity=yes` with confidence `high` or `owner`: 64 removed, 2,933 left; **the gate input**, D-023 item 7), `all` (also drop `low`: 126 removed).

**Test panel (D-023 item 6, not done yet):** pooling happens after the single scoring pass, with the rule frozen first. Nothing in this repo scores the test set.

## 3. Conventions that change numbers (read before comparing)

- **Threshold.** `report_baselines.py` and `gate2_compare.py` flag a query when its score is strictly above the 1%-FPR threshold (`>`; ties unflagged, conservative). `fpr_table.py` flags `>=` at the lowest threshold whose FPR is at most the target and prints the actual FPR. The two agree for continuous scores; they differ for the six-level `gpt6_luna` score. The 0.0 recall of `gpt6_luna` at 1% is a resolution floor, not a measurement at 1% (D-024).
- **Collisions** (a query that matches another listed entity) are held out of every headline number.
- **Cluster bootstrap** resamples entities, 2,000 replicates in the reports, 200 in the power check.
- **Normalize** (`atlas.attacks.normalize`) is the defence; each system is reported raw and `_norm`. The Gate 2 comparison picks the better of the two for each side, chosen by attacked recall on dev.

## 4. What was and was not run

Run on **dev only**: steps 1-2, 4-11, 13-16, the audit and the contamination probe. Built but never scored: the test set (step 3). Not run: Week 4 (tokenization study, encoder hardening), the n=20 revisit of the API judge (D-024), pooling of the test panel. Next steps: [NEXT_SESSION.md](NEXT_SESSION.md).

## 5. If a rerun differs

- Steps 1, 2, 5, 11, 13, 15 and `make verify`: must match byte for byte. If not, check the XML hash against `data/README.md` and the Python and `rapidfuzz` versions.
- GPU and API steps (6-10): small differences are expected (hardware rounding, model updates). Qwen scores must be read in fp32 (the 0.125-grid symptom means a bf16 readout, D-021). The OpenAI model can change under the same name; `served_model` is recorded in the `_pairs.csv`.
- A step that would overwrite data (`--fresh`, rebuilding the test set) is deliberate: the scripts refuse or ask for the flag.

# Atlas reproduction record (Days 1-49, dev and frozen test analysis)

This is the detailed historical pipeline, in run order. For current results start with [GATES.md](GATES.md) and [the supplemental analysis](week7/SUPPLEMENTAL_CHALLENGERS.md); for code ownership use [scripts/README.md](../scripts/README.md). Every command below is run from the repo root. "Deterministic" means the output is byte-identical on rerun (same XML, same seed); GPU/API steps depend on hardware or a remote model, so their saved outputs are the record and a rerun is close but not guaranteed identical.

Rules that apply to every step: the original Gate 3 system list and scores stay frozen; one separately authorized supplemental challenger test pass and its expanded blind audit are complete and locked. Nothing tunes on test or the gold slice. Seeds come from `atlas.seeds.rng_for(seed, entry_id, category)`; never print or commit `.env` or `OPENAI_API_KEY`.

## 0. Setup

```
python3 -m venv .venv && source .venv/bin/activate
git lfs pull                                  # data/raw/treasury/sdn_enhanced.xml is Git LFS (110 MB)
pip install -e ".[dev,analysis]"              # CPU steps; add ",encoder" to train or score the encoder
cp -n .env.example .env                      # fill only the API/Modal credentials for steps you run
make check                                    # ruff + pytest
make verify                                   # rebuilds steps 1, 2 and 5 (CPU, about 15 minutes; token-set scoring dominates) and compares with the committed files
```

**Dependencies.** Every local import in `src/`, `scripts/` and `tests/` is covered by `pyproject.toml`: core (`httpx`, `rapidfuzz`, `python-dotenv`), `dev`, `serve` (`modal`), `analysis` (`unidecode`), `encoder` (`torch`, `transformers`, `tqdm`), and `judge-train` (`peft`). `make install-challengers` installs all of these. The challenger Modal image pins PyTorch 2.14.1, Transformers 5.20.2, and PEFT 0.21.2; see [CHALLENGER_REPRODUCE.md](CHALLENGER_REPRODUCE.md) for commands and output hashes. Python 3.12 ran in Modal. The current CPU verification environment is Python 3.14.7 with `rapidfuzz` 3.14.6; the project does not yet have a complete dependency lock, so a fresh install must use `make verify` to check exact deterministic outputs. Historical Qwen training base/tokenizer revisions are unverified.

`make verify` is the one-command proof that the deterministic half reproduces. It writes to `/tmp/atlas_verify` and never touches `data/`.
For the deployed Gate 1 web server, create a Modal proxy token and set `MODAL_PROXY_TOKEN_ID` and
`MODAL_PROXY_TOKEN_SECRET` in `.env`; `make smoke` sends these headers.
The first cumulative API cost record uses the cost JSON already on disk as its historical baseline;
older runs that file never recorded cannot be reconstructed retroactively.

## 1. The pipeline, step by step

| # | Step | Command | Writes | Kind |
|---|---|---|---|---|
| 1 | Entity split (D-007) | `python scripts/make_split.py --seed 0` | `data/splits/split_v1.csv` | deterministic |
| 2 | Dev pairs, full size (D-014) | `make pairs` = `make_pairs.py --split dev --recall 700 --panel 3000 --tag dev`, then `make_attacked.py --tag dev` | `data/pairs/dev_{recall,panel,weak,ambiguous,attacked}.csv`, manifests | deterministic |
| 3 | Original Gate 3 test pairs and score pass | `python scripts/make_pairs.py --split test --recall 700 --panel 3000 --tag test` | `data/pairs/test_*.csv` | built once; original system list was scored once. Supplemental challenger test scoring is separately authorized after dev freeze and audit. Do not rebuild these pairs. |
| 4 | Encoder training triplets (train seeds only) | `python scripts/make_train_pairs.py` | `data/train/encoder_triplets.csv` | deterministic |
| 5 | Baseline 0: Jaro-Winkler and token-set, raw and normalized | `python scripts/score_systems.py --tag dev --systems jw,jw_norm,tokenset,tokenset_norm` | `data/results/dev_scores_{jw,jw_norm,tokenset,tokenset_norm}.csv` | deterministic |
| 6 | Baseline 1: train the encoder, then score it | `python scripts/train_encoder.py --half --out models/encoder_v1`, then `python scripts/score_systems.py --tag dev --systems "" --encoder models/encoder_v1` | `models/encoder_v1/` (not in git), `dev_scores_encoder{,_norm}.csv` | GPU (Apple MPS); see [TRAIN_ENCODER.md](TRAIN_ENCODER.md) |
| 7 | Shortlist (top 5 listed names per query) for the judges | `python scripts/make_candidates.py --encoder models/encoder_v1 --k 5` | `data/results/dev_candidates.csv` | GPU; both judges read this file, so it is committed |
| 8 | Baseline 2: Qwen3.5-2B zero-shot judge, raw then normalized | `modal run scripts/modal_judge.py --fresh`, then `modal run scripts/modal_judge.py --normalize --fresh` (Mac alternative: `score_judge.py`; do not mix machines in one file) | `dev_judge_qwen35_2b{,_norm}_pairs.csv`, `dev_scores_qwen35_2b{,_norm}.csv` | GPU; score = logit(Yes) minus logit(No), fp32 readout (D-021); [RUN_JUDGE.md](RUN_JUDGE.md) |
| 9 | Baseline 3: OpenAI judge `gpt-6-luna`, vote share of k=5 (D-018, D-022) | `python scripts/score_api_judge.py`, then the same with `--normalize` (key loaded from `.env`) | `dev_judge_gpt6_luna{,_norm}_pairs.csv`, `_cost.json`, `dev_scores_gpt6_luna{,_norm}.csv` | API; resumable, with cumulative usage recorded and `--max-cost` checked per concurrent cohort; `--fresh` re-scores dev pairs and still counts their cost |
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
| Final configuration, 3 seeds (D-028) | `make final RUN_ID=<fresh-name>` ([week4/FINAL_RUN.md](week4/FINAL_RUN.md)): A2 recipe + fusion w = 0.25 (`score_fusion.py`), then `compare_arms.py` and `seed_summary.py` | `<fresh-name>`-prefixed triplets, checkpoints and scores; a separate summary; the original D-028 artifacts remain frozen | Mac GPU; run 2026-10-29: mean 69.65% attacked recall at 1% FPR (sd 0.77, 3 seeds); frozen |
| mmBERT and Qwen SFT challengers | Historical run: `make challengers-dev`, then `make challengers-report`; see [CHALLENGER_REPRODUCE.md](CHALLENGER_REPRODUCE.md) before reproducing in a separate workspace | `models/mmbert_base_f*`, `models/judge_sft_3epoch_seed0`, and `data/results/{mmbert_challenger,qwen_sft_3epoch,qwen_d028_*}` | one Modal L4 dev submission; five-epoch mmBERT fine-tune and matched one/three-epoch Qwen SFT comparison; does not change D-028 |

**Gate 3 test analysis (frozen scores only; run repeatedly if needed):**

| Analysis | Command | Writes / reports |
|---|---|---|
| Baselines on the original and corrected-high panels | `python scripts/report_baselines.py --tag test --boot 2000` and `python scripts/report_baselines.py --tag test --boot 2000 --panel-labels data/audit/test_panel_labels.csv --drop high` | `test_baselines.json`, `test_baselines_corrected_high.json` |
| Final three-seed comparison and summary | `python scripts/compare_arms.py --tag test --boot 2000 --baseline encoder_norm --arms f0w25_norm,f1w25_norm,f2w25_norm --panel-labels data/audit/test_panel_labels.csv --out-name final_compare`, then `python scripts/seed_summary.py --tag test --compare-name final_compare` | `test_final_compare.json`, `test_final_summary.json`; report the mean/SD/range across all three seeds, never a test-selected seed |
| Operating-point table, including the API judge's reachable FPR | `python scripts/fpr_table.py --tag test --systems jw_norm,encoder_norm,f0w25_norm,f1w25_norm,f2w25_norm,qwen35_2b,gpt6_luna` and repeat with `--panel-labels data/audit/test_panel_labels.csv` | stdout only; uses `>=` and prints the actual FPR |

These are deterministic analyses of `data/results/test_scores_*.csv` and the fixed labels. They do not run a scorer, make API calls, or change a model. The test scores, candidates, panel labels, blind review, key, and manifest are frozen; do not overwrite them.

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

**Test panel (D-023 item 6):** pooling was done after the single frozen scoring pass. The owner accepted the complete blind-sheet review: 48 of the 447 pooled rows were labelled same-entity, and 399 were labelled no. Fixed labels are in `data/audit/test_panel_labels.csv`; the blind sheet, key, and hashes are recorded in `data/results/test_run_manifest.json`. The original panel has 2,999 non-collision negatives; corrected-high drops 48 owner-confirmed near-matches and has 2,951. Both panels are reported.

## 3. Conventions that change numbers (read before comparing)

- **Threshold.** `report_baselines.py` and `gate2_compare.py` flag a query when its score is strictly above the 1%-FPR threshold (`>`; ties unflagged, conservative). `fpr_table.py` flags `>=` at the lowest threshold whose FPR is at most the target and prints the actual FPR. The two agree for continuous scores; they differ for the six-level `gpt6_luna` score. The 0.0 recall of `gpt6_luna` at 1% is a resolution floor, not a measurement at 1% (D-024).
- **Collisions** (a query that matches another listed entity) are held out of every headline number.
- **Cluster bootstrap** resamples entities, 2,000 replicates in the reports, 200 in the power check.
- **Normalize** (`atlas.attacks.normalize`) is the defence; each system is reported raw and `_norm`. The Gate 2 comparison picks the better of the two for each side, chosen by attacked recall on dev.

## 4. What was and was not run

The dev pipeline and Week 4 studies are recorded above. The original Gate 3 system list was scored once on 2026-10-29; its analysis uses the frozen files and labels. The test API judge run remains the single raw `gpt-6-luna` pass authorized by D-029 (52,820 calls; estimated cost $1.194282); no second or normalized API pass is authorized. D-030's SFT result did not have a test score at the original Gate 3 freeze. The owner separately authorized one frozen mmBERT/Qwen challenger pass, completed 2026-11-05; the 10 new blind rows were owner-reviewed and locked before the supplemental report ran. See [CHALLENGER_REPRODUCE.md](CHALLENGER_REPRODUCE.md) for the dev source-snapshot limit and [the supplemental analysis](week7/SUPPLEMENTAL_CHALLENGERS.md) for the locked test report. The original Gate 3 files and manifest stay intact. Checkpoint and adapter weights are stored locally but ignored by Git; a fresh clone cannot reproduce inference until those exact hash-verified artifacts are archived or released separately.

## 5. If a rerun differs

- Steps 1, 2, 5, 11, 13, 15 and `make verify`: must match byte for byte. If not, check the XML hash against `data/README.md` and the Python and `rapidfuzz` versions.
- GPU and API steps (6-10): small differences are expected (hardware rounding, model updates). Qwen scores must be read in fp32 (the 0.125-grid symptom means a bf16 readout, D-021). The OpenAI model can change under the same name; `served_model` is recorded in the `_pairs.csv`.
- Test scoring commands refuse to write into the original `data/results` directory. Put an authorized supplemental test run in a new output directory; the original Gate 3 scores and the completed D-029 API pass remain frozen. `--fresh` is for development runs only.
- The D-028 final target and triplet builder guard their frozen paths. Older baseline and A1/A2 hardening commands use fixed paths and can overwrite their saved artifacts; reproduce them in a separate checkout with fresh output paths. The Qwen SFT trainer refuses an existing run directory.

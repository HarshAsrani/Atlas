# Atlas reproduction record (Days 1-49, dev and frozen test analysis)

This is the detailed historical pipeline, in run order. For current results start with [GATES.md](GATES.md) and [the supplemental analysis](week7/SUPPLEMENTAL_CHALLENGERS.md); for code ownership use [scripts/README.md](../scripts/README.md). Every command below is run from the repo root. "Deterministic" means the output is byte-identical on rerun (same XML, same seed); GPU/API steps depend on hardware or a remote model, so their saved outputs are the record and a rerun is close but not guaranteed identical.

Rules that apply to every step: the original Gate 3 system list and scores stay frozen; one separately authorized supplemental challenger test pass and its expanded blind audit are complete and locked. Nothing tunes on test or the gold slice. Seeds come from `atlas.seeds.rng_for(seed, entry_id, category)`; never print or commit `.env` or `OPENAI_API_KEY`.

## Phase 3 additions (dev timing and external-data preparation)

The Phase 3 [protocol](week8/PHASE3_PROTOCOL.md) and [Week 9 transfer draft](week9/PUBLIC_TRANSFER_PROTOCOL.md) govern these new commands. They leave the historical scoring path intact.

```sh
python -m scripts.phase3_tamga_overlap --pairs /tmp/atlas_tamga_check/benchmark/pairs/v1.0.jsonl
modal run scripts/modal_phase3_latency.py
```

For the first command, check out [Tamga](https://github.com/alibek-git/tamga-benchmark) at `36d4c1f2e588857ce16ebd7ca4295dd72b5fd99f` and pass its `benchmark/pairs/v1.0.jsonl` path. The script hashes the source, XML, and split, refuses to overwrite its report, and reads no model. The saved audit is `data/results/phase3_tamga_overlap.json`; use a fresh output path to reproduce it. Its exact-name filter is only a first overlap check.

The second command needs the locally preserved `models/enc_f0`, `models/mmbert_base_f0`, `models/judge_sft`, and `models/judge_sft_3epoch_seed0` directories and configured Modal credentials. The owner explicitly approved one dev/OFAC upload and L4 charge; that run completed on 2026-11-05. It hashes inputs before and after upload and wrote [the saved report](../data/results/phase3_live_latency.json), SHA-256 `9b0fd2e12c409d610568da7587a60849b1f94a6fd694db112df9e141d971dc17`. It uploaded no original or supplemental test CSVs. Reported cost is an estimate from measured warm serial throughput and [Modal's dated L4/CPU/RAM rates](https://modal.com/pricing); it is not a bill or a production request latency. The command refuses to overwrite the report, and a new paid submission needs a separate decision and output path. See [the analysis](week8/LIVE_LATENCY.md).

The optional OpenSanctions name-only fixture uses `nomenklatura==4.17.4` from revision `a9138bb9c1300c38efbbef326555099e301b561a`. On this Mac, the PyPI `PyICU` source build lacked ICU headers and `pkg-config`; a separate Conda environment with a prebuilt `pyicu` package solved that without changing Homebrew:

```sh
CONDA_PKGS_DIRS=/tmp/atlas-conda-pkgs MAMBA_ROOT_PREFIX=/tmp/atlas-mamba mamba create -p /tmp/atlas-ofac-conda -c conda-forge python=3.12 pyicu pip -y
UV_CACHE_DIR=/tmp/atlas-uv-cache uv pip install --python /tmp/atlas-ofac-conda/bin/python 'nomenklatura==4.17.4'
/tmp/atlas-ofac-conda/bin/python scripts/phase3_ofac_fixture.py --fixture /path/to/nomenklatura/tests/matching/name_based/ofac_fixtures.csv --out /tmp/phase3_ofac_fixture_recheck.json
```

Check out the stated upstream revision for the CSV. The script verifies the installed version and exact scorer/CSV SHA-256, then checks 170 public reference pairs; it refuses to overwrite an existing report. The [saved local result](../data/results/phase3_ofac_fixture.json) passed the upstream bars on 2026-11-05: 157/164 positives within five points, mean absolute delta 1.49 points, and 5/6 negatives below 0.8. Its SHA-256 is `d891e543e8dec54aaeb8d5b4f969ff59aa93384f0d6583a5ccdc93c4f543e774`. This validates the upstream fixture only; it does not score Atlas dev or test names.

With that pinned environment, `PYTHONPATH=src:. /tmp/atlas-ofac-conda/bin/python scripts/phase3_ofac_dev_baseline.py --out /tmp/atlas_ofac_dev_recheck.json` scores the saved D-028 **dev** top-five lists only. The script refuses to overwrite its [saved report](../data/results/dev_phase3_ofac_shortlist.json), SHA-256 `b8c252272b00cb7a0026f40e3e9c25cbf7cfac51e8cd37864312faa2db20989f`. The report records input hashes, exact name-only score implementation, all scores without raw names, and corrected-high operating points. Runtime and thus the full JSON hash may differ on a repeat run; compare the score map and metrics. It does not run an OpenSanctions whole-list retriever or score test rows.

For D-039, the completed `modal run scripts/modal_phase3_bf16_dev.py` call uploaded the three saved dev pair CSVs, identical D-028 top-five files, two saved Qwen adapters, pinned base metadata, and judge code; it uploaded no test file or OFAC XML. Its [non-overwriting raw report](../data/results/phase3_vllm_bf16_full_dev.json), SHA-256 `cf65dcf041884c84d0988ec0ab6ff4aa1a57ab25e11e0a26353b50e28c5c8a54`, records all 10,597 dev query scores for each adapter. The local `python -m scripts.phase3_bf16_calibrate` read only scores and corrected-high labels and wrote the [BF16-specific calibration](../data/results/dev_phase3_router_bf16_calibration.json), SHA-256 `285f058b245b3125527e890029f820045bc97c948c819a56c6717bb10289d4fc`, and trace, SHA-256 `57d4c17ffbe004b4b8417acade1669717e90a2d7abe12428306dab3a3100dcf2`. The completed call was `fc-01M6QDPRYKN5CM2GPZW9DKHZ2M`; these commands refuse to overwrite their saved outputs, so use a separate checkout or output path for reproduction. Do not resubmit this call or use the old held-out tests for calibration.

The BF16 repeat call `fc-01M6RH6JZPEX3YBECKMXZD9WXR` completed on 2026-11-06. `make -f Phase3.mk bf16-repeat-audit` records drift between the earlier saved BF16 dev runs; `make -f Phase3.mk bf16-repeat-plan` fixes 504 dev IDs, including every routed negative and the near-cutoff routed positives. The separately approved `scripts/modal_phase3_bf16_repeat.py` scored them across three server starts, and `make -f Phase3.mk bf16-repeat-report` wrote the [failed acceptance report](../data/results/phase3_bf16_repeat_report.json): 4/7/7 decision flips and 27/2,933 false alerts per start. The BF16 cutoff remains unselected. The separately approved full-dev float32-head call `fc-01M6RN4PDDW8ERV07EVJCQ8WM0` and local `make -f Phase3.mk fp32-dev-compare` are complete; the [comparison](../data/results/dev_phase3_router_fp32_comparison.json) fits the three-epoch router at 84.98% attacked recall and 29/2,933 false alerts on dev. The later float32-head repeat also failed; neither vLLM policy is selected. Deployment timing remains open. None of these commands belongs in a general `make check` target.

`make -f Phase3.mk fp32-repeat-plan` fixed a separate [496-query dev plan](../data/results/phase3_fp32_repeat_plan.json): all 422 routed negatives and every routed query within 0.25 logit of the float32-head cutoff. Its three-start zero-flip rule forbids a cutoff refit. The owner separately authorized `make -f Phase3.mk fp32-repeat-score`, which uploaded only dev inputs and adapters to one L4 call. The local [failed report](../data/results/phase3_fp32_repeat_report.json) records 5/5/3 decision flips and 30/31/29 false alerts against the fixed maximum of 29. This job is independent of the D-045 external pair score and read no old test file.

**Accelerated Transformers candidate (D-046).** `make -f Phase3.mk transformers-repeat-plan` created the [run lock](../data/results/phase3_transformers_repeat_plan.json) before GPU scoring, SHA-256 `7d2dfe86ab43430cd9d727f2bfd8e23b2ba7e70363fea517413a0e67bdc88d94`. The ignored `data/private/phase3_transformers_repeat_inputs.json` contains exactly 3,704 routed dev query strings and their saved D-028 top-five names, without labels. The plan pins those IDs, the original D-038 policy, the three-epoch Qwen adapter, code and input hashes, package versions, and the official `causal-conv1d` wheel digest. It requires a compiled CUDA convolution and three fresh model processes. Its acceptance rule requires zero decision flips versus the original dev trace and between starts, and no more than 29 false alerts on the 2,933 corrected-high dev negatives. The first image build [stopped before inference](../data/results/phase3_transformers_preflight_failure.json) because its CUDA 13 wheel mismatched PyTorch 2.10's CUDA 12.8 build. The first CUDA 12 call [failed remote input verification](../data/results/phase3_transformers_repeat_run1_failure.json), and the next [failed at extension import](../data/results/phase3_transformers_repeat_run2_failure.json); both plans and errors are archived. The final approved call `fc-01M795QHCX7NWHC0R572HHQN8P` scored the full fixed cohort on three starts. `make -f Phase3.mk transformers-repeat-report` produced the [failed gate report](../data/results/phase3_transformers_repeat_report.json): seven identical flips per start versus the original trace, zero between starts, and 30/2,933 dev false alerts. The compiled extension was loaded. The Modal image uploaded only the caption-only dev input, plan and scorer code, and the saved three-epoch Qwen adapter; it did not upload test files, OFAC XML, or OpenSanctions pairs. The original D-038 cutoff remains unchanged; Qwen is not enabled for active decisions. These commands refuse overwrite, so reproduction needs a separate checkout/output path and a separately approved paid call.

The gated OpenSanctions Pairs v1 preparation is local and score-free. After accepting its [dataset terms](https://huggingface.co/datasets/sanctions-er-anon/opensanctions_pairs), put `HF_TOKEN` in ignored `.env`, run `pip install -e ".[dev,analysis]" -r requirements-phase3.txt`, and run these commands **once, in order, in a fresh checkout**:

```sh
make -f Phase3.mk pairs-fetch
make -f Phase3.mk pairs-screen
make -f Phase3.mk pairs-components
make -f Phase3.mk pairs-select
make -f Phase3.mk pairs-overlap-audit
make -f Phase3.mk pairs-review
make -f Phase3.mk pairs-stage1
```

The fetch pins revision `836dd9d1f0d91f479f275765ac428cca0a6f19cb` and SHA-256 `4044cf5f6edb0d2cdccf11326063f905408224c3b2fe261baa0d779d80a0edd1`, and copies the 409 MB archive to ignored `data/private/`. The screen compares all Atlas train/dev/test entity names and provenance; the component audit detects contradictory negative labels; the selection applies the source, fuzzy, component, and source-share rules without model scores. The exhaustive spot check uses 120 fixed selected pairs and records zero blocked-search misses among their 240 captions; it cannot establish coverage for every alias. The original 600-row draw and key remain private as a reserve; `pairs-stage1` makes the owner-approved nested 300-row blind sheet. The [blind-review instructions](week9/BLIND_REVIEW.md) explain which sheet to fill; `make -f Phase3.mk pairs-review-check` validates stage one and writes a hash/ID-only audit summary before adjudication and a final evaluation lock. All commands refuse to overwrite outputs; do not open either key while reviewing or redistribute gated rows with Atlas's public benchmark. The candidate selection is **not** an external result.

With no independent reviewer available, D-045 allows only a separate exploratory raw-label comparison. After the preparation commands above, run `make -f Phase3.mk pairs-explore-split` and `make -f Phase3.mk pairs-explore-inputs` in a fresh checkout. Both are score-free. The first reads the pinned local archive, selection, and sealed review worksheet; its [split manifest](../data/results/phase3_opensanctions_exploratory_split_manifest.json) records the deterministic 2,000/6,000 partition and source-balance checks. The second extracts only the exploratory captions into an ignored CSV with no labels or metadata; its [input manifest](../data/results/phase3_opensanctions_exploratory_inputs_manifest.json) records hashes. All 600 audit rows stay in the unscored partition.

The owner chose the council's split: preserve the 300 owner labels as a separate score-blind audit, and compare exploratory model scores only with the original Pairs v1 labels on the disjoint 2,000. `make -f Phase3.mk pairs-explore-freeze` writes the [run lock](../data/results/phase3_opensanctions_exploratory_run_manifest.json) **before** inference; it hashes the split, label-free captions, seven-method scorer, model artifacts, and analysis code. The first approved L4 call [failed during container import](../data/results/phase3_opensanctions_exploratory_attempt1_failure.json) before scoring; its manifest is archived and the corrected upload was locked separately. The separately approved replacement call `fc-01M78NNS6DAWAHRMB8YCV64FCY` succeeded. `make -f Phase3.mk pairs-explore-score` uploaded only 2,000 captions, four saved model directories, Qwen pin, scoring code, and hash manifests; it wrote seven ignored label-free score CSVs and a public [hash/timing receipt](../data/results/phase3_opensanctions_exploratory_run_receipt.json). The script refuses overwrite and verifies uploaded hashes. `make -f Phase3.mk pairs-explore-report` then combined those scores with local upstream labels to write the [person/organization report](../data/results/phase3_opensanctions_exploratory_report.json): tie-aware AUROC, paired allocation-group bootstrap intervals, and source diagnostics. The old Gate 3 and supplemental test files were never read. Run these non-overwriting commands in a fresh checkout to reproduce saved artifacts.

## 0. Setup

```
python3 -m venv .venv && source .venv/bin/activate
git lfs pull                                  # data/raw/treasury/sdn_enhanced.xml is Git LFS (110 MB)
pip install -e ".[dev,analysis]"              # CPU steps; add ",encoder" to train or score the encoder
cp -n .env.example .env                      # fill only the API/Modal credentials for steps you run
make check                                    # ruff + pytest
make verify                                   # rebuilds steps 1, 2 and 5 (CPU, about 15 minutes; token-set scoring dominates) and compares with the committed files
```

**Dependencies.** Historical imports in `src/`, `scripts/` and `tests/` are covered by the frozen `pyproject.toml`: core (`httpx`, `rapidfuzz`, `python-dotenv`), `dev`, `serve` (`modal`), `analysis` (`unidecode`), `encoder` (`torch`, `transformers`, `tqdm`), and `judge-train` (`peft`). `make install-challengers` installs those historical extras. The separate `requirements-phase3.txt` pins `huggingface-hub` for the gated source fetch. The challenger Modal image pins PyTorch 2.14.1, Transformers 5.20.2, and PEFT 0.21.2; see [CHALLENGER_REPRODUCE.md](CHALLENGER_REPRODUCE.md) for commands and output hashes. Python 3.12 ran in Modal. The current CPU verification environment is Python 3.14.7 with `rapidfuzz` 3.14.6; the project does not yet have a complete dependency lock, so a fresh install must use `make verify` to check exact deterministic outputs. Historical Qwen training base/tokenizer revisions are unverified.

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

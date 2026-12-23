# Week 12 release package — preparation, not publication

**Status, 2026-11-14:** the repository already tracks generated pairs, audit files, and fixed score CSVs; this page prepares a reviewed release revision and separate model/dataset publishing. The owner chose to package all eight evaluated artifacts locally. No model-hosting upload, separate dataset package, article, or video has been published. The eight weight files and supporting config/tokenizer files are inventoried in the [42-file artifact manifest](../../data/results/release_model_artifact_manifest.json), totaling 2,809,407,832 bytes. All eight weight hashes matched the supplemental freeze or training logs on 2026-11-14.

Three family archives now exist only under ignored `data/private/release_staging/`. Their private `archive_manifest.json` records each archive SHA-256 and the source-manifest hash. Each tar member was independently rehashed against the public 42-file inventory, with all 42 files covered exactly once. This is local preservation and packaging, **not** publication or an outbound weight-license decision.

**Local recheck, 2026-12-20:** all 42 inventoried model files and all three complete archive hashes match their manifests. All 54 checked artifact references in the original test manifest and supplemental score/report manifests match. Ruff, formatting, and all 148 tests pass; `make verify` rebuilt 10 deterministic dev artifacts, each checked byte-for-byte against its saved counterpart. Local file links in 11 release-facing documents resolve. The supplemental freeze check found one current-source mismatch: `pyproject.toml` changed after the freeze in the CI fix; its pre-fix Git version matches the recorded hash, and the other 79 inputs match. The [reproduction record](../CHALLENGER_REPRODUCE.md) explains this distinction. This is a checkout check, not clean-clone verification.

| Local archive | Files | SHA-256 |
|---|---:|---|
| `atlas-d028-three-seeds.tar` | 15 | `d5a1dd2faf0331e9ca2e8684f12824bb47382f2f63cfc8c7057c3b2997835f17` |
| `atlas-mmbert-five-epoch-three-seeds.tar` | 15 | `d568b1de69caf10e1317ad2dbefb699160f88ac568332b3ca7b8d8caf39b1169` |
| `atlas-qwen-lora-one-and-three-epoch.tar` | 12 | `a8acbaaf869972289ea1974924b67e3f5ee707a9362f822dba53a8ad0c6d15b7` |

## Proposed release set for owner review

| Package | Exact scope | Card and release condition |
|---|---|---|
| D-028 encoder | All three `enc_f0`, `enc_f1`, `enc_f2` checkpoint directories and training logs; report all seeds | [D-028 draft card](../week7/MODEL_CARD.md); preserve the [Sentence Transformers base](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) Apache-2.0 attribution and choose derived-weight terms |
| mmBERT challenger | All three five-epoch `mmbert_base_f*` directories and training logs | [mmBERT draft card](MMBERT_MODEL_CARD_DRAFT.md); preserve the [mmBERT base](https://huggingface.co/jhu-clsp/mmBERT-base) MIT attribution and choose derived-weight terms |
| Qwen judge | One- and three-epoch LoRA adapter directories, both run records, and the adopted scoring-base commit | [Qwen adapter draft](QWEN_ADAPTER_CARD_DRAFT.md); preserve the [Qwen base](https://huggingface.co/Qwen/Qwen3.5-2B) Apache-2.0 attribution; explicitly say that the historical training-base revision is unverified |
| Benchmark | Atlas-generated split, train/dev/test pairs, attacks, audit provenance and labels, score manifests, and aggregate reports | [Datasheet](../DATASHEET.md) and [CC BY 4.0 scope](../../data/LICENSE.md); owner reviews exact files and label provenance before upload |

Keep the raw OFAC snapshot under its own Treasury attribution, outside the Atlas CC BY grant. The current Git repository already carries that snapshot through LFS; a separate dataset upload can point to the official source and published checksum rather than duplicate it. Do not include ignored `data/private/`, gated OpenSanctions rows, the 6,000-pair holdout, `.env`, proxy credentials, or private score keys in a public package. The public [Week 9 exploratory aggregate](../week9/EXPLORATORY_RESULTS.md) may describe its selected raw-upstream-label comparison, with the dataset's CC BY-NC terms and identity-label limits clearly stated.

The owner chose the all-eight local package; public upload remains a separate decision. The already tracked name-level files need an explicit file-level provenance and terms review before repackaging them on a dataset host. A smaller release can still include code, deterministic generator, fixed aggregate reports, and artifact hashes, but it cannot claim clean-clone **inference** reproduction until the matching weights are accessible to a fresh clone. Do not select a single seed from test performance.

For that review, the current Git index contains 1 split file, 24 pair files, 12 training files, 19 audit files, and 231 result files. A local, ignored `data/private/release_staging/benchmark_file_inventory_20261220.csv` lists those 287 paths, sizes, hashes, and CSV headers without copying rows; it excludes the untracked Phase 3 outputs and raw sources. Pair, audit, and result CSVs include name/query or candidate columns; audit CSVs can also include owner reasons. The CC BY grant explicitly covers the first four generated-data directories to the extent Atlas holds rights, but does not explicitly cover `data/results/`. These are inventory facts, not a determination that every file is suitable for a new public package. Review individual files and third-party terms before distribution.

## Claims tied to evidence

| Public claim | Fixed evidence and population | Boundary |
|---|---|
| Formal Gate 3: D-028 mean 68.4% attacked recall at 1% benchmark FPR | [Original test summary](../../data/results/test_final_summary.json), original 2,951-negative corrected-high panel, three seeds | Generated OFAC-derived attacks; owner-audited negatives; no live precision claim |
| Supplemental: mmBERT 76.9%, Qwen pipelines 86.5% and 86.3% | [Separate supplemental report](../../data/results/supplemental_challengers/test_report.json), 2,947-negative corrected-high panel and its [audit lock](../../data/results/supplemental_challengers/audit_lock_manifest.json) | Later authorized pass; Qwen uses D-028 seed-0 top five; no same-shortlist zero-shot test control |
| Matched warm L4 latency and rate estimates | [Endpoint measurement](../week10/DEPLOYED_MEASUREMENT.md), 300 balanced dev names per path and client level | Shadow Qwen, one warm session per path; rate estimate is not a bill or production p99 |
| Exploratory external pair ranking | [Week 9 aggregate](../week9/EXPLORATORY_RESULTS.md), 2,000 selected pairs against raw upstream labels | Gated rows and key remain private; no independent identity adjudication or whole-list claim |
| Cold-start latency | Five initial attempts and the [December 20 and 22 retries](../week10/DEPLOYED_MEASUREMENT.md#cold-retry-2026-12-22) | One full five-path round across the retries; the planned three-round comparison remains incomplete |

The owner-assisted negative-label procedure and which panel corrections affect the original versus supplemental metrics are documented in the [datasheet](../DATASHEET.md) and both reports. The 34 owner-versus-upstream disagreements concern a separate, unscored OpenSanctions review reserve; they are not errors measured on the 2,000 scored pairs. The trained models used OFAC-derived data before that gated dataset was fetched. None of these facts replaces independent identity validation for a stronger claim.

## Reproduction checks

1. In the current checkout, `PATH="$PWD/.venv/bin:$PATH" make check` passed 148 tests, Ruff, and format checks on 2026-11-14. `PATH="$PWD/.venv/bin:$PATH" make verify` rebuilt the deterministic dev split, pairs, attacks, and four baseline score files under `/tmp/atlas_verify`; every byte comparison with the committed files passed. Neither command reran a test scorer or called a remote model.
2. Before release, commit and push the reviewed source, documentation, and permitted fixed outputs. Do not commit ignored model files or `.env`. The current endpoint work is still uncommitted, so a clean clone cannot yet contain it.
3. In a new clone at the exact release commit, run `git lfs pull`, create a Python environment, `make install`, `make check`, and `make verify`. Compare the saved Gate 3 and supplemental report hashes with their manifests. Recompute headline analysis only from the frozen score files and locked audit labels in a separate scratch copy; never rerun an old test scorer or overwrite the originals.
4. Restore any approved model directories from the archived or published artifacts and compare every file with `data/results/release_model_artifact_manifest.json`. Only then claim a clean-clone inference path. The [historical dev-source gaps](../CHALLENGER_REPRODUCE.md) and Qwen training-base revision limit remain even after weight publication.
5. Check links, licenses, model cards, README numbers, and the [60-second demo outline](DEMO_60S.md) against the fixed reports. State the cold retries' one-complete-round limit and keep them separate from the warm measurements.

## Decisions still needed

- Decide the benchmark-file release scope, including whether the owner-reviewed name-level audit rows should be public or represented by aggregate counts only. All eight model artifacts are locally packaged; their public release still needs separate approval.
- Choose outbound licenses and hosting locations for derived checkpoints and adapters after reviewing their upstream notices. The existing Apache-2.0 code and CC BY 4.0 generated-data choices do not by themselves assign a weight license.
- Confirm the terms for the numeric score files already tracked in `data/results/` and for any separate reposting of them; the current `data/LICENSE.md` names `splits/`, `pairs/`, `train/`, and `audit/` explicitly.
- Review the final results article and activate Hugging Face PRO only when ready to publish it. The article and any public upload are separate approval steps.

The 1,500–2,000-word [design draft](../week11/DESIGN_DRAFT.md) and README are being checked against the completed warm study. Gate 5 is open because the frozen cold protocol has not produced the planned three complete rounds. Gate 6 requires the final design document, a short real demo, an accurate README, and the clean-clone verification above; a stronger independently adjudicated OpenSanctions identity claim is outside the exploratory release.

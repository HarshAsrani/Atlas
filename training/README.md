# Judge training

## Case B judge-SFT ablation (D-030)

This is a single post-Gate-2, exploratory negative-result ablation. It trains Qwen3.5-2B with
label-only LoRA on 2,500 distinct train entities sampled from `triplets_a2.csv`: each contributes
one positive pair and one mined negative (5,000 balanced examples). It runs one epoch with seed 0
and the frozen `atlas.judge.messages` prompt. It does not use rationales, dev labels for training,
the test set, the API judge, or the frozen encoder configuration.

The Modal entrypoint runs training once, scores the existing dev top-5 shortlist with the trained
adapter, and compares it with the committed zero-shot Qwen and final encoder dev scores. It reports
clean and attacked recall at 1% FPR on the original, corrected-high, and corrected-all dev panels,
plus paired entity-cluster bootstrap intervals for the attacked recall differences. These are
exploratory dev results and do not change Gate 2 or Gate 3.

```sh
modal run scripts/modal_judge_sft.py
```

The job uses an L4 with a three-hour timeout. It saves the adapter under `models/judge_sft/`, the
run record under `data/results/judge_sft_runs/caseb_label_only_seed0/`, and the dev scores and
comparison under `data/results/`. The local Modal CLI needs the existing `huggingface` secret and
`atlas-hf-cache` volume. The current host has no CUDA or MPS GPU; a local training path is not
expected to work on it.

For local GPU use, install `.[encoder,judge-train]`, then run
`python scripts/train_judge_sft.py --out <fresh-run-directory>`. The adapter is written under
`<fresh-run-directory>/adapter/`; pass that directory to `scripts/score_judge.py --adapter`
and evaluate with `scripts/compare_judge_sft.py` using the same dev files. Never train into
the saved `models/judge_sft/` directory.

## Dev smoke runs

- `scripts/modal_serving_smoke.py` starts a temporary vLLM 0.32.0 server on Modal L4 with the
  finished adapter, checks Latin and Unicode prompts, verifies that the adapter changes responses
  or log-probabilities, and records server startup plus warm request latency. The successful
  dev-only result is `data/results/serving_smoke.json`; details and the vLLM key-path workaround
  are in `docs/week4/SERVING_SMOKE.md`.
- `scripts/fragility_smoke.py` summarizes the existing final-encoder dev scores on `phonetic` and
  `flooding` with entity-cluster bootstrap intervals. It does not run model inference and reads no
  test files.

The serving and fragility smoke paths are complete. The serving check uses a temporary remapped
copy of the adapter inside Modal; `models/judge_sft/` remains unchanged.

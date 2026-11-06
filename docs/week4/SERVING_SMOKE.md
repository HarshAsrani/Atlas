# Week 4 serving smoke

**Status (2026-11-04): passed, dev-only.** The corrected Modal run served Qwen3.5-2B with the
`atlas-sft` adapter on an L4 using vLLM 0.32.0. Modal app `ap-aKj93KtaiS6v2Hg1S5Pk39`, function
call `fc-01M6JE74RYSX46JRCDSS2YMMZG`; full diagnostics are in
[`data/results/serving_smoke.json`](../../data/results/serving_smoke.json). Three earlier attempts
are preserved as `data/results/serving_smoke_attempt1.json` through `serving_smoke_attempt3.json`.

The first runs exposed a silent key-path mismatch: this text-only PEFT adapter uses keys beginning
`base_model.model.model.`, while vLLM's Qwen3.5 wrapper expects the text model under
`language_model.model.`. vLLM registered the adapter but ran base weights when none of the keys
matched. The smoke now copies the adapter into the temporary Modal container and remaps the 372
tensor keys to `base_model.model.model.language_model.` before serving; the saved SFT adapter is
unchanged. This workaround matches the [upstream vLLM diagnosis and key-remap workaround](https://github.com/vllm-project/vllm/issues/49354).
Prefix caching is disabled for the base-versus-adapter comparison.

All four prompts returned valid Yes/No responses. The dev-only score-flip pair changed from base
`Yes` to adapter `No`; the Latin, Arabic, and Cyrillic examples kept the same response, while their
top-token log-probabilities changed. The maximum absolute change among shared top-token entries was
4.815. vLLM listed both models and emitted no unsupported-LoRA-weight warnings.

| Measurement | Result |
|---|---:|
| Kernel preparation | 130.13 s |
| vLLM server ready | 332.46 s |
| First adapter request | 0.934 s |
| Warm base request median (3 samples) | 75.43 ms |
| Warm adapter request median (3 samples) | 80.59 ms |

These are smoke timings from one cold L4 run, not a production latency benchmark. The smoke verifies
that this Qwen3.5 judge adapter is applied through the vLLM serving path and that the Latin/Unicode
requests return parseable answers. It does not exercise the encoder/router or establish Gate 4
end-to-end latency. No test data or test scorer was used.

The smoke uses an isolated Modal image; the older Gate 1 app using Qwen2.5-1.5B and vLLM 0.8.5 was
not changed. Reproduce with:

```sh
modal run scripts/modal_serving_smoke.py
```

The script saves the detailed response, log-probability, warning, and timing diagnostics to
`data/results/serving_smoke.json` and refuses to overwrite an existing result.

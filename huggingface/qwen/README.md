---
language: multilingual
library_name: peft
base_model: Qwen/Qwen3.5-2B
tags:
- name-matching
- lora
- research
---
# Atlas Qwen name-judge adapters

These are one- and three-epoch LoRA adapters in `judge_sft` and `judge_sft_3epoch_seed0`; the Qwen base weights are not included. Neither adapter is a standalone identity verifier or compliance system. The outbound adapter license must be chosen before publication. The [Qwen3.5-2B base](https://huggingface.co/Qwen/Qwen3.5-2B) lists Apache-2.0; preserve its attribution and notices.

Both adapters used 5,000 balanced label-only pair examples from 2,500 training entities; seed 0, effective batch 8, learning rate 2e-4, LoRA rank 8, alpha 16, and dropout 0.05. The judge uses a `Yes` minus `No` first-token logit margin on the D-028 top-five candidates, not a calibrated match probability. The supplemental scoring used base and tokenizer revision `15852e8c16360a2fea060d615a32b45270f8a8fc`; the original training-base revision is unverified. See the Atlas [white paper](https://github.com/HarshAsrani/Atlas/blob/main/WHITE_PAPER.md).

On a separate corrected 2,947-negative test panel, the one- and three-epoch full shortlist pipelines reached **86.5%** and **86.3%** attacked recall at 1% panel FPR. Their paired difference was −0.1 points (95% interval −2.2 to +2.2). The held-out test did not include a zero-shot Qwen control on the same shortlist. The endpoint uses D-028 for active decisions and Qwen only in shadow because the proposed router failed its repeat gate.

| Directory | Adapter SHA-256 |
|---|---|
| `judge_sft` | `d4daa1b79e49a07eabbcd1fb8c2bcf03a6b5096e82cf27fe03587160c8593a44` |
| `judge_sft_3epoch_seed0` | `338d095364fd88580edf196d0cfc4c814bd3dd8e6ea652dbfa7066b84b40f478` |

Download the repository and load the chosen adapter subdirectory with the pinned Qwen base and PEFT. Atlas's inference code supplies the exact prompt, tokenizer, first-token scoring, and shortlist; the repository root is not a standalone model.

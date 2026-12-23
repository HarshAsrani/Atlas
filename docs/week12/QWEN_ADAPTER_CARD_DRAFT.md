# Atlas Qwen name judge — adapter-card draft

**Release status:** local draft; neither adapter has been published. These are two LoRA adapters for the [Qwen3.5-2B base](https://huggingface.co/Qwen/Qwen3.5-2B), whose current model card lists Apache-2.0. The adapters do not include the 2B base weights. Choose the outbound adapter license and retain Qwen attribution before upload.

## What the adapters do

Given a screened name and one listed candidate at a time, the judge compares the first-answer-token `Yes` and `No` logits and produces a margin. The Atlas pipeline scores the fixed D-028 `enc_f0` top-five shortlist and takes its best candidate. It cannot recover a true name missing from that shortlist and is not a whole-list replacement. The one- and three-epoch adapters are separate research comparators; neither is the active endpoint policy.

Do not interpret the margin as a calibrated probability or use it to block a person or organization. The live endpoint uses D-028's `alert`/`clear` decision; Qwen outputs are labeled **shadow** only because optimized active-router repeat gates failed.

## Training and base-model provenance

- Both adapters used the same 2,500 training entities and 5,000 balanced label-only pair examples (2,500 `Yes`, 2,500 `No`), derived from A2 train triplets SHA-256 `ab58f675df880280344cb26c9271ebc45438735a2ac874afb7887fb9e91fa106`. They use no rationale supervision.
- Seed 0, microbatch 2, gradient accumulation 4, effective batch 8, maximum length 256, learning rate `2e-4`; LoRA rank 8, alpha 16, dropout 0.05, targeting linear modules. The one-epoch run had 625 steps; the three-epoch run had 1,875.
- Saved run records list an NVIDIA L4, PyTorch `2.14.1+cu130`, Transformers `5.20.2`, and PEFT `0.21.2`. They are [one epoch](../../data/results/judge_sft_runs/caseb_label_only_seed0/run.json) and [three epochs](../../data/results/judge_sft_runs/caseb_label_only_3epoch_seed0/run.json).
- The historical training-base commit was not recorded. For the supplemental test, D-032 adopted Qwen model and tokenizer commit `15852e8c16360a2fea060d615a32b45270f8a8fc`; that pin identifies the **scored** base and does not retroactively identify the original training base. See the [base reference](../../data/results/qwen_base_reference.json).

| Adapter | Local directory | Adapter-weight SHA-256 |
|---|---|---|
| One epoch | `models/judge_sft/` | `d4daa1b79e49a07eabbcd1fb8c2bcf03a6b5096e82cf27fe03587160c8593a44` |
| Three epochs | `models/judge_sft_3epoch_seed0/` | `338d095364fd88580edf196d0cfc4c814bd3dd8e6ea652dbfa7066b84b40f478` |

Both local adapter weights matched their saved run records and supplemental freeze on 2026-11-14. The freeze includes adapter config and tokenizer hashes as well as weights.

## Evaluation

On the separately frozen [supplemental held-out benchmark](../week7/SUPPLEMENTAL_CHALLENGERS.md), the one-epoch D-028-shortlist pipeline reached **86.5% attacked recall** and 98.4% clean recall at the corrected-high 1%-FPR evaluation point. The three-epoch pipeline reached **86.3%** and 98.6%. The paired three-minus-one attacked-recall difference was −0.1 points (95% entity-cluster interval −2.2 to +2.2), so this test did not establish that longer training helped. These are pipeline scores: the D-028 shortlist and postprocessing are part of each method. There was no same-shortlist zero-shot Qwen control in this supplemental test, so it does not isolate the causal test-set effect of SFT.

In the [matched deployed warm dev load](../week10/DEPLOYED_MEASUREMENT.md), 16-client p50/p99 end-to-end latency was 1,235/2,225 ms for the one-epoch always-on shadow path, 2,087/3,872 ms for the three-epoch always-on shadow path, and 1,280/2,570 ms for the three-epoch 30% band shadow path. The band invoked Qwen on 76/300 balanced dev requests. These separate warm sessions are not cold-start or production measurements. The 30% router cutoff is a dev fit that failed the active serving decision gate.

The [OpenSanctions exploratory pair comparison](../week9/EXPLORATORY_RESULTS.md) measures ranking against raw upstream labels on 2,000 selected pairs, a different task and denominator. Owner disagreements and lack of independent identity adjudication limit the claim.

## Limits and release requirements

The source benchmark uses generated attacks and a single-owner corrected negative panel. The judge sees name strings, not identifiers or analyst evidence. Flooding remains difficult even for these pipelines. Report the base-model commit used for scoring, adapter and tokenizer hashes, the exact D-028 shortlist recipe, training logs, and the missing historical training revision with every release. Publish neither adapter as a verified standalone sanctions screener. Add repository URLs, immutable revisions, and an outbound license only after release approval.

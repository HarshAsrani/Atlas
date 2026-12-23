# Judge training

The Qwen LoRA experiments trained label-only judges on Atlas-derived training pairs. They used fixed prompts and separate one- and three-epoch adapters; neither adapter is the active endpoint decision policy. See the [white paper](../WHITE_PAPER.md) for the training recipe, comparison, and limitations.

Historical training commands and run notes are on the local `codex/research-archive` branch. Training requires the relevant model dependencies and GPU resources. The original and supplemental test passes are frozen; do not rerun their scorers or overwrite saved artifacts.

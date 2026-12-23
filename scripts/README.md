# Scripts

The main release commands are `make check`, `make verify`, `make verify-freeze`, and `make demo`; see the [reproduction guide](../REPRODUCE.md). Reusable functions live in `src/atlas/`.

The remaining scripts preserve historical training, scoring, auditing, and Modal studies. They may require model weights, gated data, API credentials, a GPU, or fresh output paths. The original and supplemental held-out test scorers have already run and must not be rerun or overwrite the saved artifacts. Detailed historical commands are available on the local `codex/research-archive` branch.

`python -m scripts.stage_huggingface` builds verified local Hugging Face candidates; see the [release guide](../huggingface/README.md).

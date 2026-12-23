# Atlas

Atlas is a research benchmark for multilingual name matching under generated spelling and script changes. It combines an OFAC-derived, entity-split dataset, an audited negative panel, model comparisons, and a measured research endpoint. It is **not a compliance product or an identity-verification system**.

The frozen three-seed encoder reached **68.4% attacked recall at 1% panel false-positive rate**. In a separate later evaluation, mmBERT averaged **76.9%** and Qwen shortlist pipelines reached **86.5%** and **86.3%**. These scores use generated queries and different corrected negative panels; they are not real-world accuracy. [Method and results](WHITE_PAPER.md).

## Get started

Requires Python 3.10+, Git LFS, and the pinned OFAC snapshot. From a fresh clone:

```sh
git lfs pull
python3 -m venv .venv
source .venv/bin/activate
make install
make check
```

`make verify` independently rebuilds the deterministic development artifacts; it can take several minutes. `make verify-freeze` checks the historical held-out inputs and saved result manifests once the model weights are restored. See [REPRODUCE.md](REPRODUCE.md) for requirements, verification limits, and an endpoint demo.

## Contents

- [White paper](WHITE_PAPER.md): problem, design decisions, results, limitations, and further work.
- [Reproduction guide](REPRODUCE.md): setup, checks, artifacts, and release boundaries.
- [Hugging Face release guide](huggingface/README.md): model cards and locally staged release candidates.
- `src/atlas/`, `scripts/`, `tests/`, and `data/`: reusable code, experiment entry points, tests, and benchmark artifacts.

The original and supplemental test scorers are closed. Recheck their saved artifacts rather than rerunning them. Detailed weekly notes, experiments, and decision logs are preserved on the local `codex/research-archive` branch; that branch must also be pushed if they should be available remotely.

## License and status

Atlas-authored code and documentation use [Apache-2.0](LICENSE); specified generated benchmark material uses [CC BY 4.0](data/LICENSE.md), subject to source rights. Model checkpoints have separate upstream obligations and their outbound terms remain to be chosen. An older OpenSanctions CSV remains in Git history under CC BY-NC terms and should be reviewed before public release. The model weights and separate Hugging Face packages are not yet published.

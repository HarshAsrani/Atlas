# Hugging Face release preparation

This directory contains four draft Hub cards and a file-level benchmark manifest. The model candidates include all three D-028 seeds, all three mmBERT seeds, and both Qwen adapters. The dataset candidate includes the 56 generated split, pair, training, and audit files in `dataset_manifest.json`. Its audit files contain name-level rows and owner review reasons. Raw Treasury files, OpenSanctions files, scores, credentials, and private review data are excluded.

## Build the local candidates

After restoring the 42 inventoried model files under `models/`, run:

```sh
python -m scripts.stage_huggingface
```

The script checks every source and copied file against its manifest, refuses to overwrite an existing staging directory, and writes four candidate repositories under ignored `data/private/huggingface-release/`. It copies files; the staged checkpoints are independent of the originals. No network call or upload is made. To regenerate, choose a fresh output path with `--out`.

| Candidate folder | Proposed repository | Contents |
|---|---|---|
| `d028/` | `harshasrani/atlas-d028` | Three encoder seed subdirectories and model card |
| `mmbert/` | `harshasrani/atlas-mmbert` | Three mmBERT seed subdirectories and model card |
| `qwen/` | `harshasrani/atlas-qwen-judge` | Two LoRA adapter subdirectories and model card; no Qwen base weights |
| `dataset/` | `harshasrani/atlas-name-matching` | Draft dataset card and generated benchmark candidate |

Model roots intentionally contain multiple subdirectories, not a single root-level checkpoint. Download a repository and pass a specific local subdirectory to Atlas's loaders. The Qwen adapter requires its separately obtained base and the adopted scoring revision recorded in the card. The proposed names are not claims that remote repositories already exist.

## Review before upload

1. Review `dataset_manifest.json` and every selected dataset file, especially name-level rows and owner reasons. The checked-in `data/results/` score files have separate unresolved release terms and are not included in this dataset candidate.
2. Choose outbound licenses for the derived model weights, add the selected Hub `license` metadata to each model card, and retain the applicable upstream attributions and license notices. The cards name their upstream bases but deliberately do not assert a new model-weight license.
3. Review the model and dataset cards against [WHITE_PAPER.md](../WHITE_PAPER.md), including the Qwen training-base and independent-label limitations. The GitHub links in the Hub cards become public only when Atlas is published.
4. Review the old OpenSanctions CSV and its noncommercial attribution in Git history before making the GitHub repository public. It is not in these candidate packages.
5. Record the release commit and run the clean-clone checks in [REPRODUCE.md](../REPRODUCE.md). Keep the archive branch available if users need the original dated research history.

## Upload after review

The local `hf` CLI is signed in as `harshasrani`. No Hub repository is created or uploaded by the staging command. After confirming the names, terms, and exact staged files, create each repository privately and confirm its visibility before uploading; `--private` does not change the visibility of an existing repository. For example, for a new D-028 repository:

```sh
hf repos create harshasrani/atlas-d028 --private
hf upload harshasrani/atlas-d028 data/private/huggingface-release/d028 . --private
```

Use the same pattern for the two other model folders. For the dataset, add `--repo-type dataset` to both commands and use the dataset folder. The commands create or write external repositories and can upload several gigabytes; inspect the exact paths and repository visibility first. Publish only after review. See the official [Hub model-card](https://huggingface.co/docs/hub/model-cards), [dataset-card](https://huggingface.co/docs/hub/datasets-cards), and [upload](https://huggingface.co/docs/huggingface_hub/guides/upload) documentation.

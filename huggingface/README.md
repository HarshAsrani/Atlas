# Hugging Face packages

The four Hub packages contain all three D-028 seeds, all three mmBERT seeds, both Qwen adapters, and the 58 generated split, pair, training, and audit files listed in `dataset_manifest.json`. The dataset includes name-level rows and owner review reasons, approved by the project owner. Its original development audit file remains frozen; a separate file records the owner's later acceptance of all 553 development labels. Raw Treasury files, OpenSanctions files, scores, credentials, and private review data are excluded.

Atlas model artifacts use Apache-2.0 with applicable upstream notices retained. Atlas-generated benchmark material uses CC BY 4.0 to the extent Atlas holds rights; the dataset card credits OFAC as the source of names. An older OpenSanctions CSV remains in Git history under CC BY-NC terms.

## Build local packages

After restoring the 42 inventoried model files under `models/`, run:

```sh
python -m scripts.stage_huggingface
```

The script checks each artifact against its manifest, refuses to overwrite an existing staging directory, and copies four independent candidate repositories under ignored `data/private/huggingface-release/`. It does not upload anything. To regenerate, choose a fresh output path with `--out`.

| Folder | Hub repository | Contents |
|---|---|---|
| `d028/` | `HarshAsrani/atlas-d028` | Three encoder seed subdirectories and model card |
| `mmbert/` | `HarshAsrani/atlas-mmbert` | Three mmBERT seed subdirectories and model card |
| `qwen/` | `HarshAsrani/atlas-qwen-judge` | Two LoRA adapter subdirectories and model card; no Qwen base weights |
| `dataset/` | `HarshAsrani/atlas-name-matching` | Dataset card and generated benchmark files |

Model roots contain multiple subdirectories, not a single checkpoint. Download a repository and pass a specific local subdirectory to Atlas's loaders. The Qwen adapter requires its separately obtained base and the adopted scoring revision recorded in its card. The GitHub links in Hub cards become public when Atlas is published. For reproduction, see [REPRODUCE.md](../REPRODUCE.md); the archive branch preserves the original dated research history.

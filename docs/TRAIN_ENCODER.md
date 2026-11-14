# Train the encoder on your Mac (baseline 1)

**Historical Day 19 baseline guide.** The current frozen Gate 3 and challenger instructions are in [REPRODUCE.md](REPRODUCE.md) and [CHALLENGER_REPRODUCE.md](CHALLENGER_REPRODUCE.md). For a new baseline reproduction, choose a fresh `--out` directory and do not overwrite the saved local checkpoints or scores. The branch and push examples below describe the original collaboration, not a required current workflow.

You train it; I score it. This is the whole procedure. Training is the only step that needs the Mac's GPU. Scoring on the dev set also runs there (it needs the repo's data, which you have), so **the weights do not have to come back to me for Day 19**: you push two small score files and I take it from there.

## What is being trained

A multilingual BERT-style bi-encoder (`paraphrase-multilingual-MiniLM-L12-v2`, 118M parameters; D-016) is fine-tuned so that a perturbed or attacked name lands next to its listed name and away from look-alike names. Training data: 36,851 triplets (anchor, listed name, hard negative) from **train entities only**, committed at `data/train/encoder_triplets.csv`. Anchors are clean perturbed queries and attacked queries; the three held-out attacks (homoglyph, phonetic, flooding) are not in it. At scoring time a query's score is its best cosine similarity to any string on the screening list.

## Steps

**1. Set up** (a few minutes; the base model, about 470 MB, downloads on first use)

```
git lfs pull      # the OFAC XML is Git LFS; start from a clean checkout of the intended commit
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,encoder]"
python -c "import torch; print(torch.backends.mps.is_available())"  # expect True on Apple silicon
```

**2. A short trial** (confirms the download and the GPU; tells you how long the full run takes)

```
python scripts/train_encoder.py --limit 2560 --epochs 1 --out models/trial
```

It prints a loss line every 50 steps and the total time. The full run is 575 steps (2 epochs of 36,851 triplets at batch 128), about 29 times the 20 steps of this trial.

**3. The full run**

```
python scripts/train_encoder.py --half --out models/encoder_v1
```

I expect roughly 5-20 minutes on Apple silicon, but I have not measured it; trust the trial. `--batch N` sets the batch size (default 128; try 64 or 32 on a 16 GB Mac; the step count rises as it falls: 36,851 / N per epoch). A smaller batch also means fewer in-batch negatives per step, so the model differs slightly; the log records the value. Defaults for the other options: `--epochs 2`, `--lr 2e-5`, `--max-len 48`, `--seed 0`, device auto (mps, then cuda, then cpu), `--limit` off, `--half` off. If MPS raises an unsupported-operation error, run with `PYTORCH_ENABLE_MPS_FALLBACK=1`, or force the CPU with `--device cpu` (much slower). What to check at the end: the loss line should fall from a first-50 mean of about 2-3 to well under 1. `models/encoder_v1/train_log.json` records the settings, versions, the SHA-256 of the triplets and of the weights.

**4. Score it on dev** (about 5-10 minutes on the GPU; embeds 42,719 listed strings and 10,597 queries, with and without `normalize`)

```
python scripts/score_systems.py --tag dev --systems "" --encoder models/encoder_v1
```

Queries and the list are lowercased first (D-017). This writes `data/results/dev_scores_encoder.csv` and `dev_scores_encoder_norm.csv`.

**5. Push the small files** (weights are git-ignored on purpose)

```
git add data/results/dev_scores_encoder.csv data/results/dev_scores_encoder_norm.csv models/encoder_v1/train_log.json
git commit -m "Encoder baseline: dev scores and training log"
git push origin <your-branch>
```

Then tell me; I run `scripts/report_baselines.py` and the power rerun.

## Getting the weights back later

Day 19 does not need them. They are needed later: the encoder's role in the routed system (Weeks 8-9), scoring the **test** set once with the *same* weights at Gate 3, the Modal deployment, and the model release in the plan. Options, in the order I would pick:

1. **Hugging Face Hub (recommended).** The plan already ends with a Hub release, and you are allowing `huggingface.co` for me anyway.
   `pip install huggingface_hub && huggingface-cli login`, then `huggingface-cli upload YOUR_NAME/atlas-encoder-v1 models/encoder_v1 .` (create the repo **private** first, make it public at release). For me to pull a private repo I need a read-only token as an environment secret named `HF_TOKEN`; a public repo needs none. The base model is Apache-2.0 and the training data is derived from public-domain OFAC data.
2. **GitHub Release asset.** `gh release create encoder-v1 models/encoder_v1.tar.gz` (up to 2 GB, no repository bloat). I can only fetch it if the environment allows the release download host; I have not checked.
3. **Git LFS in this repository.** It works with the existing setup, but GitHub's free LFS quota is 1 GB of storage and 1 GB of bandwidth a month, the XML already uses 110 MB, every clone and pull of the weights counts as bandwidth, and the history keeps every version. I would not.

Whichever you pick, record the weights SHA-256 from `train_log.json` in the commit message, and score the test set only with weights whose hash matches.

## Reproducibility, honestly

Everything on the data side is seeded and hashed. Training is seeded (`--seed 0`), but GPU kernels, especially on MPS, are not bit-exact, so a rerun will give a slightly different model. That is why the log records the versions and the hashes, and why the scores file you push is the evidence for Day 19, not a promise that the run can be repeated bit for bit. If the encoder ends up as a headline number, train it more than once (the plan budgets three seeds for the final configuration, D-009).

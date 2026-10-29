# Run the Qwen3.5-2B judge on your Mac (baseline 2)

The judge never sees the 42,719-string list. The trained encoder first picks its 5 best listed strings for every query (the shortlist); the judge reads each (query, candidate) pair and answers Yes or No; a query's score is its best pair score (D-019). Score = logit(Yes) minus logit(No) at the answer token, thinking mode off (Qwen3.5-2B is non-thinking by default).

**1. Update and shortlist** (needs `models/encoder_v1`; a few minutes)
```
git pull --no-rebase origin claude/exciting-gauss-ri8t02
pip install -e ".[encoder]"
python scripts/make_candidates.py --encoder models/encoder_v1 --k 5
git add data/results/dev_candidates.csv && git commit -m "Encoder shortlist (k=5) for the judge baselines" && git push origin claude/exciting-gauss-ri8t02
```
Push it: the frontier-API baseline reuses the same shortlist from the sandbox.

**2. A trial** (downloads the model, about 4.5 GB; prints a sanity check first, a match should score above a non-match)
```
python scripts/score_judge.py --limit 200 --fresh            # --fresh rescores; without it finished pairs are skipped
```
It prints pairs per second. The full run is 52,985 pairs per variant. If memory is tight add `--batch 8`. I have not measured the speed: the 2B model uses a hybrid attention whose fast kernels are CUDA-only, so on Apple silicon it falls back to plain PyTorch ("falling back to its reference PyTorch implementation" warnings are expected). Use the trial rate to estimate hours; the run resumes if interrupted (rerun the same command).

**3. The two variants** (raw query, then normalized query; D-016 item 14). Run the raw one first: the normalized run reuses the raw score for every query that `normalize` leaves unchanged (83% of dev queries), so it only scores about 9,000 pairs, roughly 30 minutes at 5 pairs/s.
```
python scripts/score_judge.py
python scripts/score_judge.py --normalize
```

**4. Push the results**
```
git add data/results/dev_scores_qwen35_2b*.csv data/results/dev_judge_qwen35_2b*_pairs.csv
git commit -m "Qwen3.5-2B judge: dev scores" && git push origin claude/exciting-gauss-ri8t02
```

Note (2026-10-26): the scorer now computes the output layer for the last token only (`logits_to_keep=1`); before, it computed 248,000-word-vocabulary logits for every token of every prompt, a large waste of time and memory. Scores are unchanged (checked on a tiny model), but rescore trial rates.

## Faster: on a Modal GPU (same scripts, same scores file layout)

If the laptop is too slow, `scripts/modal_judge.py` runs `score_judge.py` on an L4 GPU. It needs the shortlist (`data/results/dev_candidates.csv`, already pushed), `pip install -e ".[serve]"` and either a one-time `modal setup` or `MODAL_TOKEN_ID` and `MODAL_TOKEN_SECRET` in the repo-root `.env`. When using token fields, export them before starting the Modal CLI:

```
set -a; source .env; set +a
```

The script loads `ATLAS_GPU` from `.env` too. Create a Hugging Face read token (huggingface.co/settings/tokens) and store it separately in Modal, never in chat: `modal secret create huggingface HF_TOKEN=<token>`. It makes downloads authenticated and faster. Do not upload the whole `.env` as a Modal secret. The GPU runs only while the command runs (D-001).

```
git pull --no-rebase origin claude/exciting-gauss-ri8t02
modal run scripts/modal_judge.py --limit 200 --fresh        # a trial: progress bar and rate; --fresh rescores
modal run scripts/modal_judge.py --batch 16                 # raw variant, full; set ATLAS_GPU=A100-80GB in .env to choose that GPU
modal run scripts/modal_judge.py --normalize --batch 16  # then the normalized variant
git add data/results/dev_scores_qwen35_2b*.csv data/results/dev_judge_qwen35_2b*_pairs.csv
git commit -m "Qwen3.5-2B judge: dev scores (Modal L4)" && git push origin claude/exciting-gauss-ri8t02
```

- Results are saved to a Modal volume every two minutes, so a timeout or a stopped run resumes when you repeat the command; the two CSVs are copied into `data/results/` when a run finishes.
- Use one machine per variant: do not mix scores from the Mac and from Modal in one file (the GPUs differ slightly in rounding). If you have partial Mac results, ignore them and run the raw variant on Modal from the start. The 200-pair trial is stored in the same volume and reused.
- The GPU image installs `flash-linear-attention`, so the plain-PyTorch warning for the linear attention goes away; the `causal_conv1d` warning stays (building it needs a CUDA compiler image, about 10-20 minutes of build and untested; skipped, its fallback costs little).
- I have not run this: I could not test Modal or the L4 speed from my sandbox. Do the 200-pair trial first and read the pairs/s and the sanity line. Cost = GPU hours x the L4 price on your Modal dashboard; note it in the ledger (PROJECT_PLAN §5).

**If it is slower than it should be:** `modal run scripts/modal_judge.py::profile` (set `ATLAS_GPU=A100-80GB` in `.env` first to try another GPU) times prompt building and the model forward at batch 16 to 256 and prints the profiler's top operations (about 5 minutes, output in the logs). Send the output; it shows whether the time goes to arithmetic, kernel launches or tokenizing. Untested: written without a GPU.

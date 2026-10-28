# Final configuration, 3 seeds (Week 4, D-028)

Trains the selected system three times (seeds 0, 1, 2), scores each on dev, compares each with the original baseline, and writes the summary and freeze record. About one hour on the Mac, no GPU credits. The configuration is the A2 recipe plus fusion with token-set at w = 0.25 (D-028).

**Run (after `git pull origin claude/serene-wright-hj8g4y`)**
```
caffeinate -i make final 2>&1 | tee final.log
```
Per seed it builds the triplets (mining with `encoder_v1`), trains with batch 32, scores the encoder, and runs the fusion with a w = 0 check (printed as `check: largest difference ... 0.000000`). At the end it runs `compare_arms.py` (each seed against `encoder_norm`) and `seed_summary.py`, which prints the per-seed table and the mean, sd and range of attacked recall at 1% FPR. A seed that fails stops the run; rerun only that seed with `make final-seed SEED=n`, then the last two commands by hand:
```
python scripts/compare_arms.py --baseline encoder_norm --arms f0w25_norm,f1w25_norm,f2w25_norm \
  --panel-labels data/audit/dev_panel_labels.csv --out-name final_compare
python scripts/seed_summary.py
```

**Push (the train logs matter this time: they hold the hashes of the frozen weights)**
```
git add data/train/triplets_f*.csv data/train/triplets_f*_manifest.json \
  data/results/dev_scores_enc_f*.csv data/results/dev_scores_f*w*_norm.csv \
  data/results/dev_final_compare.json data/results/dev_final_summary.json models/enc_f*/train_log.json
git commit -m "Final configuration, seeds 0-2: dev scores, summary and freeze record (D-028)"
git push origin claude/serene-wright-hj8g4y
```
Weights stay out of git. Keep `models/enc_f0` to `enc_f2` on disk: the test run needs them, and the hashes in the summary identify them. Before the test run, upload them somewhere durable (a private Hugging Face repo) so the frozen weights exist off the Mac.

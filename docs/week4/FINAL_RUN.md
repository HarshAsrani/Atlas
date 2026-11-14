# Final configuration, 3 seeds (Week 4, D-028)

Trains the selected system three times (seeds 0, 1, 2), scores each on dev, compares each with the original baseline, and writes the summary and freeze record. About one hour on the Mac, no GPU credits. The configuration is the A2 recipe plus fusion with token-set at w = 0.25 (D-028).

**Reproduce from the frozen repository**
```
caffeinate -i make final RUN_ID=repro1 2>&1 | tee final-repro1.log
```
The default `make final` names are frozen. `RUN_ID=repro1` writes to distinct triplet, checkpoint,
score and report names so the D-028 artifacts stay intact. Use a new `RUN_ID` for each reproduction.

Per seed it builds the triplets (mining with `encoder_v1`), trains with batch 32, scores the encoder, and runs the fusion with a w = 0 check (printed as `check: largest difference ... 0.000000`). At the end it runs `compare_arms.py` (each seed against `encoder_norm`) and `seed_summary.py`, which prints the per-seed table and the mean, sd and range of attacked recall at 1% FPR. The reports for a reproduction are `data/results/dev_final_compare_<RUN_ID>.json` and `dev_final_summary_<RUN_ID>.json`. If a seed fails after writing any artifact, preserve those files and restart the full run with a new `RUN_ID`.

**Push the original D-028 run (the train logs hold the frozen weight hashes)**
```
git add data/train/triplets_f*.csv data/train/triplets_f*_manifest.json \
  data/results/dev_scores_enc_f*.csv data/results/dev_scores_f*w*_norm.csv \
  data/results/dev_final_compare.json data/results/dev_final_summary.json models/enc_f*/train_log.json
git commit -m "Final configuration, seeds 0-2: dev scores, summary and freeze record (D-028)"
git push origin claude/serene-wright-hj8g4y
```
Weights stay out of git. Keep `models/enc_f0` to `enc_f2` on disk: the test run needs them, and the hashes in the summary identify them. Before the test run, upload them somewhere durable (a private Hugging Face repo) so the frozen weights exist off the Mac.

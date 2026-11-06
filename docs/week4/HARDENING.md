# Encoder hardening on your Mac (Week 4, D-027)

**Historical Week 4 run.** `make hardening` writes fixed `enc_a1` and `enc_a2` triplet, model, and score paths. Do not rerun it in this checkout: it can overwrite the saved arm artifacts. Use a separate checkout with fresh output paths for a new reproduction. The D-028 final checkpoints have their own frozen-output guard.

Three training arms against the current encoder, selected on dev by a rule fixed in D-027. Arm A0 is the encoder you already trained (`models/encoder_v1`, scores in the repo as `encoder` / `encoder_norm`); nothing to rerun for it. Each arm trains in minutes to an hour on Apple silicon, as `encoder_v1` did. Weights stay out of git; the small `train_log.json` files are committed.

**All at once (unattended, about an hour):** after step 0 below, run `caffeinate -i make hardening 2>&1 | tee hardening.log`. It does steps 1-3 in order and stops at the first error. Then do step 4.

**0. Update and check**
```
git lfs pull  # start from a clean checkout of the intended commit
pip install -e ".[dev,encoder]"
python scripts/make_train_pairs.py --out-dir /tmp/v1check && cmp /tmp/v1check/encoder_triplets.csv data/train/encoder_triplets.csv && echo ok
```
The last line proves the default build still reproduces the v1 triplets byte for byte (it must print `ok`).

**1. Arm A1: hard negatives mined with the v1 encoder**
```
python scripts/make_train_pairs.py --mine-from models/encoder_v1 --name triplets_a1
python scripts/train_encoder.py --triplets data/train/triplets_a1.csv --batch 32 --half --out models/enc_a1
python scripts/score_systems.py --tag dev --systems "" --encoder models/enc_a1 --encoder-name enc_a1
```

**2. Arm A2: A1 plus a training mix aimed at the weak attacks** (middle_truncation, translit_collapse, abbreviation, legal_suffix sampled 3 times as often; 30% of attacked names get a second attack on top)
```
python scripts/make_train_pairs.py --mine-from models/encoder_v1 --weak-boost 3 --stack 0.3 --name triplets_a2
python scripts/train_encoder.py --triplets data/train/triplets_a2.csv --batch 32 --half --out models/enc_a2
python scripts/score_systems.py --tag dev --systems "" --encoder models/enc_a2 --encoder-name enc_a2
```

**3. Compare with the baseline and apply the rule** (a few minutes; the bootstrap is the slow part)
```
python scripts/compare_arms.py --baseline encoder_norm --arms enc_a1_norm,enc_a2_norm \
  --panel-labels data/audit/dev_panel_labels.csv
```
It prints, per arm: attacked pooled recall at 1% FPR on the gate panel, the paired gain over `encoder_norm` with a 95% CI, the clean-recall change, and whether the arm is selectable (CI lower bound above 0 and clean recall down by at most 2 points). Then a per-attack table; the three held-out attacks (homoglyph, phonetic, flooding) are starred and play no part in the choice.

**4. Push**
```
git add data/train/triplets_a*.csv data/train/triplets_a*_manifest.json \
  data/results/dev_scores_enc_a*.csv data/results/dev_hardening_compare.json models/enc_a*/train_log.json
git commit -m "Encoder hardening arms A1 and A2 (D-027): dev scores and comparison" && git push origin claude/serene-wright-hj8g4y
```

**Arm A3: fuse the A2 encoder with token-set (scoring only, no training; D-027).** Flooding stayed at 9.4% after A2, so the A3 condition is met. For every query and every listed name, `fused = (1 - w) x cosine + w x token-set`; the query's score is its best fused score. Weights 0.1, 0.25 and 0.5 (0.5 was fixed in advance as the primary), plus 0 as a plumbing check that must reproduce `enc_a2_norm`. About 10 minutes.
```
git pull origin claude/serene-wright-hj8g4y
make arm-a3 2>&1 | tee hardening_a3.log
git add data/results/dev_scores_a3w*_norm.csv data/results/dev_a3_compare.json
git commit -m "Encoder hardening arm A3 (fusion weights 0.1, 0.25, 0.5): dev scores and comparison" && git push origin claude/serene-wright-hj8g4y
```
The log ends with `check: largest difference between w = 0 and enc_a2_norm: ...` (it must be about 0.0000), then the comparison table against A2 and the `selected:` line.

**Same training settings as v1.** `encoder_v1` was trained with `--batch 32` (2,302 steps, 889 s on the Mac; see its `train_log.json`), so every arm uses `--batch 32` with the defaults for the rest (2 epochs, lr 2e-5, max length 48, seed 0, `--half`) and starts from the same base model, not from `encoder_v1`. Only the triplets differ. A larger batch (the script default is 128) changes the number of in-batch negatives and can swamp memory on a laptop, which makes the run slower and the comparison unfair.

**Notes.** Training is seeded (`--seed 0`) but GPU kernels are not bit-exact, so expect small run-to-run drift; the final configuration gets 3 seeds later. `train_log.json` records torch and transformers versions. The mining step embeds about 37,000 anchors and 12,000 names with the v1 encoder, a few minutes on the Mac.

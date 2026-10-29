# Gate 3 test-panel audit checklist

Follow this only after the test scoring rule and system list are frozen, and after the one permitted scoring pass has finished. The API judge is excluded unless the owner first decides to lift D-022's dev-only rule. Do not compute a test metric until all audit labels are fixed.

## Before opening the blind sheet

- [ ] Confirm the system list matches the recorded Gate 3 rule. The default test pool is `jw_norm`, `encoder_norm`, `qwen35_2b_norm`, `f0w25_norm`, `f1w25_norm`, and `f2w25_norm`; include `gpt6_luna` only if the owner has decided to send test names to the API.
- [ ] Confirm each selected system's test score file was written once and is final.
- [ ] Record SHA-256 hashes for all selected `data/results/test_scores_*.csv` files in the test run manifest before labelling any negative. Record the system list and the manifest hash too.
- [ ] Build the pool and blind sheet from those frozen files:

  ```sh
  python scripts/make_pool_review.py --tag test \
    --key-out data/audit/test_pool_key.csv
  ```

  The script's default test system list omits `gpt6_luna`. If D-022 is explicitly lifted, name the full frozen list with `--systems ... gpt6_luna`.
- [ ] Keep `test_pool_review_blind.csv` separate from `test_pool_key.csv` while reviewing. The sheet shows the query and five shortlist candidates, without the panel kind, system names, scores, or `name_id`.

## Review and lock labels

- [ ] Apply the D-023 rubric consistently. For people, the same surname with a clearly different given name is No; spelling or transliteration variants of the given name, or a truncated name with the rest matching, are Yes. For organizations, the same core name with only filler or legal words differing is Yes; an extra distinctive word or a merge of two entities is No.
- [ ] Record `same_entity`, confidence (`high` or `low`), and a short reason for each pooled row. Use the key only to map reviewed pool IDs back to panel `name_id` values.
- [ ] The owner reviews every pooled row marked Yes or low confidence, plus a random 10% of the remaining pooled rows. Draw the spot-check deterministically with `atlas.seeds.rng_for(0, pool_id, "test_pool_spotcheck")` and record the selected IDs and seed in the run manifest.
- [ ] Fix the labels in `data/audit/test_panel_labels.csv` with `name_id,same_entity,confidence,source,reason`. Record owner review provenance; do not change labels after this point.
- [ ] Only after the label file is fixed, compute and report the original-panel and corrected-panel test results. Keep the score files, their hashes, the blind sheet, key, labels, system list, and run manifest together as the audit record.

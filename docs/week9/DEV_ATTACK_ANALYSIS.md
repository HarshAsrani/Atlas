# Saved-dev attack failure analysis

This is a **development-set diagnostic**, generated from saved scores and the selected router trace on 2026-11-05. The [machine-readable counts](../../data/results/dev_phase3_attack_failures.json) can be rebuilt from the repository root with `python -m scripts.phase3_dev_attack_failures --out /tmp/atlas-dev-attack-failures.json` and compared byte-for-byte with `cmp data/results/dev_phase3_attack_failures.json /tmp/atlas-dev-attack-failures.json`. The script reads the OFAC XML only to identify whether a target entity's primary name or strong alias appears in the fixed D-028 top five. It runs no model, API, or held-out test scorer, records input hashes, checks the counts against the saved dev sweep, and refuses to overwrite an existing result.

The table uses 6,885 collision-free attacked dev queries. Each standalone model uses its own threshold fitted on the **same corrected-high dev negatives** for at most 1% FPR; the router uses the selected 30% dev band and its separate judge cutoff. D-028 and mmBERT score the whole list. Both Qwen adapters score D-028's fixed top five. mmBERT here is seed 0; all three seeds remain in the [saved sweep](../../data/results/dev_phase3_router_sweep.json). “Judged” is the share of attacked queries sent to Qwen, not a traffic estimate.

| Attack | Queries | Target absent from top five | D-028 recall | mmBERT recall | Qwen 1 epoch recall | Qwen 3 epoch recall | Router recall | Router judged |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Flooding | 699 | 49 | 19.3% | 36.6% | 54.8% | 55.8% | 49.6% | 59.9% |
| Middle truncation | 517 | 69 | 42.6% | 46.2% | 55.9% | 62.7% | 57.8% | 67.5% |
| Phonetic | 473 | 27 | 44.8% | 60.7% | 84.1% | 86.3% | 71.0% | 61.1% |
| Transliteration collapse | 563 | 36 | 53.8% | 70.5% | 91.3% | 92.5% | 81.2% | 59.9% |
| Abbreviation | 610 | 24 | 61.5% | 73.3% | 92.6% | 93.0% | 85.9% | 74.1% |
| Affix strip | 208 | 3 | 84.1% | 90.9% | 94.2% | 94.7% | 92.8% | 49.5% |
| Legal suffix | 699 | 7 | 83.4% | 91.7% | 97.1% | 98.1% | 94.6% | 48.6% |
| Inversion | 668 | 3 | 91.5% | 92.8% | 86.5% | 93.1% | 96.7% | 30.7% |
| Reorder | 668 | 3 | 91.0% | 94.5% | 94.5% | 97.0% | 97.3% | 30.1% |
| Homoglyph | 499 | 3 | 90.6% | 96.0% | 98.2% | 98.4% | 97.4% | 28.7% |
| Zero width | 699 | 3 | 91.6% | 97.1% | 98.6% | 98.3% | 97.7% | 23.2% |
| Unicode normalization | 582 | 3 | 91.9% | 96.6% | 98.1% | 98.1% | 97.9% | 24.2% |

Flooding and middle truncation are the clearest remaining weak spots. Of 699 flooding cases, 49 had no known target name in the top five and 260 had the target present but the three-epoch Qwen pipeline still did not alert at its standalone dev cutoff. For middle truncation, those counts were 69 and 130 of 517. These are distinct retrieval and decision diagnostics; they do not prove which stage caused any individual error. A different shortlisted name can also produce an alert.

Across all attacks, the router recovered 1,067 queries that D-028 alone would have cleared and lost 64 that D-028 alone would have alerted, for a net gain of 1,003/6,885 on this fitted dev set. Its largest absolute recoveries were flooding (225) and abbreviation (156); middle truncation had 109 recoveries but also 30 losses. The top-five target was absent in 230/6,885 attacked queries. Another 815 router misses had a known target name in the top five, so simply widening retrieval would not address all misses. Further work should inspect blinded examples of flooding and truncation, then test any proposed fix on newly sealed data rather than refitting to these dev counts.

These attack categories are generated from Atlas's OFAC-derived names. The results are useful for debugging and for describing the architecture's limits, but they are not independent transfer evidence or a production error rate.

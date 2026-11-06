# Public dataset assessment for Phase 3

**2026-11-05 decision:** use public data for an external transfer check, as requested by the owner. No external rows have been scored. A name-pair benchmark can test name matching outside Atlas; it does not by itself validate whole-list OFAC screening, a router, or real customer traffic.

| Candidate | Fit and labels | Access and release terms | Decision |
|---|---|---|---|
| [OpenSanctions Pairs, pinned 2025-12-09 snapshot](https://huggingface.co/datasets/sanctions-er-anon/opensanctions_pairs) | 755,540 pairs from sanctions/OSINT records; expert pair judgments. Suitable for a **name-only pairwise transfer** slice, with metadata hidden from every system. The source task is record deduplication, so name-only errors may be irreducible. | Publicly described, but the files require sign-in and acceptance of CC BY-NC 4.0 terms. Keep rows outside Atlas's CC BY 4.0 release; publish only permitted aggregate results, code, source revision, and row identifiers/hashes. | **Primary candidate** for independently judged pairs. Check access, source overlap, label semantics, and negative composition before freezing a slice. No performance claim yet. |
| [Tamga v1.0](https://github.com/alibek-git/tamga-benchmark) at Git commit `36d4c1f` | 5,102 Cyrillic/Central Asian name pairs. OFAC alias positives, Wikidata label positives and negatives, and rule-generated positives. Useful for a narrow cross-script diagnostic, but labels are mostly constructed from source records rather than separately adjudicated by analysts. | Corpus CC BY 4.0; code MIT. Local read-only checkout under `/tmp/atlas_tamga_check`, outside Atlas. | **Secondary diagnostic only.** Exclude OFAC-sourced pairs and all detected Atlas entity/name overlaps before scoring. Do not use it to claim independent adjudication or an end-to-end screening result. |

## Tamga overlap screen already completed

The local Tamga `benchmark/pairs/v1.0.jsonl` has 1,250 `ofac-sdn` positive pairs, 3,107 `wikidata` pairs (496 positive, 2,611 negative), and 745 `synthetic` positive pairs. Against Atlas's frozen October 2026 OFAC XML parsed with `atlas.seeds.load_seeds`, **1,248 of 1,250 OFAC source IDs** are still present; **1,249 of 1,250** OFAC pairs have at least one exact normalized Atlas name or strong alias, and 1,246 have both. The Wikidata and synthetic groups have 79 and 5 pairs, respectively, with at least one exact normalized Atlas name or strong alias. This check used `atlas.seeds.norm_key`; it is an initial exact-name screen, not a full entity crosswalk or proof that the remaining rows are independent of all training data.

After dropping the 1,250 OFAC-sourced pairs, the candidate pool has 3,852 pairs: 1,241 positives and 2,611 negatives. Further overlap and label checks will reduce it. That negative count is below the [Phase 3 protocol's](PHASE3_PROTOCOL.md) 3,000-negative target for a stable 1%-FPR headline, so report counts and uncertainty instead. Tamga's Cyrillic focus also cannot establish performance across Atlas's full attack mix.

## Before an external score

1. Pin the chosen dataset revision and checksum. Obtain the OpenSanctions files under their terms if that is the chosen primary slice; do not copy gated or noncommercial rows into the Atlas release.
2. Audit overlap with **all** Atlas train, dev, and test entities and name strings, including aliases, source IDs, and normalized/fuzzy variants. Record exclusions and the resulting positive/negative counts.
3. Fix a name-only pairwise input format, label rubric, model list, thresholds, sampling, and analysis before reading model outputs. Use existing dev scores for any tuning; leave the original and supplemental test passes closed.
4. Publish this as a **pairwise transfer check**. A separate independently sourced list-screening sample with candidate-generation truth and credible negatives is still needed for an end-to-end external screening claim.

Sources: [OpenSanctions dataset card](https://huggingface.co/datasets/sanctions-er-anon/opensanctions_pairs), [OpenSanctions matcher-data documentation](https://www.opensanctions.org/docs/opensource/pairs/), [Tamga repository](https://github.com/alibek-git/tamga-benchmark), and its [source and license notes](https://github.com/alibek-git/tamga-benchmark/blob/main/docs/data-sources.md). This assessment is source screening and does not change any Atlas frozen artifact.

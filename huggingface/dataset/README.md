---
pretty_name: Atlas adversarial name-matching benchmark
language: multilingual
license: cc-by-4.0
tags:
- name-matching
- synthetic
- research
---
# Atlas adversarial name-matching benchmark

This dataset contains Atlas-generated splits, pairs, training triplets, and audit files for research on name variation. It is not intended for real sanctions screening or identity verification. Atlas-generated material is offered under CC BY 4.0 to the extent Atlas holds rights; raw Treasury data and source facts are outside that grant.

Source: U.S. Department of the Treasury, Office of Foreign Assets Control ([OFAC Sanctions List Service](https://ofac.treasury.gov/sanctions-list-service)), enhanced Specially Designated Nationals list snapshot dated 2026-10-15. The source XML has SHA-256 `50eab89b83c0c9dc2e8344792562f77bfe69c88a212b571d7ce43443de456fe1`.

Entities connected by a shared normalized name or alias are grouped before the train/dev/test split. The benchmark contains deterministic generated attacks and negative panels. Owner-accepted, sometimes model-assisted audit labels correct known near-match negatives; they are not independent multi-rater identity judgments. Results and limitations are in the Atlas [white paper](https://github.com/HarshAsrani/Atlas/blob/main/WHITE_PAPER.md).

The development-panel file contains 553 labels; 363 were originally recorded as unreviewed model drafts. On 2026-12-22 the owner confirmed having reviewed and accepted all 553 labels and reasons; the underlying review date and method were not recorded. `data/audit/dev_panel_labels_owner_confirmed.csv` records this confirmation for each row, while its `source` column preserves original provenance. The frozen `dev_panel_labels.csv` is unchanged. The original test panel's 447 audit labels were owner-accepted; the supplemental review added ten owner labels.

The dataset includes name-level generated rows and owner review reasons. It excludes raw OFAC files, gated OpenSanctions material, the separate OpenSanctions holdout and review rows, credentials, and score files whose release terms remain undecided. The original and supplemental held-out scorers are closed; use the saved reports rather than retuning on test. The split, pairs, training and audit files are organized under `data/`; this repository does not provide a curated single-table Dataset Viewer configuration.

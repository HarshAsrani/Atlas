---
pretty_name: Atlas adversarial name-matching benchmark
language: multilingual
license: cc-by-4.0
tags:
- name-matching
- synthetic
- research
---
# Atlas benchmark — release candidate

This draft describes the Atlas-generated split, pairs, training triplets, and audit files derived from the 2026-10-15 US Treasury OFAC enhanced SDN snapshot. It is for research on name variation, not real sanctions screening or identity verification. The Atlas-generated material is offered under CC BY 4.0 to the extent Atlas holds rights; raw Treasury data and source facts are outside that grant. Attribute [OFAC](https://ofac.treasury.gov/sanctions-list-service) separately.

Entities connected by a shared normalized name or alias are grouped before the train/dev/test split. The benchmark contains deterministic generated attacks and negative panels. Owner-accepted, sometimes model-assisted audit labels correct known near-match negatives; they are not independent multi-rater identity judgments. Results and limitations are in the Atlas [white paper](https://github.com/HarshAsrani/Atlas/blob/main/WHITE_PAPER.md).

The candidate contains name-level generated rows and owner review reasons, which require a file-level review before upload. It excludes raw OFAC files, gated OpenSanctions material, the separate OpenSanctions holdout and review rows, credentials, and score files whose release terms remain undecided. The original and supplemental held-out scorers are closed; use the saved reports rather than retuning on test. The split, pairs, training and audit files are separately organized under `data/`; the repository is not yet a curated single-table Dataset Viewer configuration.

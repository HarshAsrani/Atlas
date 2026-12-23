# Atlas mmBERT encoder — model-card draft

**Release status:** local draft; no checkpoint has been published. This card covers the three five-epoch mmBERT challenger seeds, not the formal D-028 Gate 3 system. The [mmBERT base card](https://huggingface.co/jhu-clsp/mmBERT-base) currently lists MIT terms; retain its attribution and notices in any derived-weight release. Choose the outbound checkpoint license before upload.

## What the model does

Atlas fine-tuned `jhu-clsp/mmBERT-base` as a multilingual name encoder. The whole-list screen mean-pools and normalizes embeddings, then fuses cosine similarity with Atlas's normalized token-set score at weight `0.25`. It takes the maximum score over listed primary names and strong aliases. A checkpoint alone is not the complete screening system: normalization, fusion, list snapshot, and evaluation cutoff are recorded separately.

This is a research comparator for generated name variations. It is not an identity verifier, probability of a match, or an approved sanctions-screening service. It must not make automatic legal or compliance decisions.

## Training and provenance

- Three separate seeds (`mmbert_base_f0`, `f1`, `f2`) used the D-028 A2 triplet recipe: hard negatives, 3× sampling for four weak trained attacks, and a second attack on 30% of attacked training names.
- Each seed used full encoder fine-tuning for five epochs, batch size 32, learning rate `2e-5`, maximum length 48, and 5,755 steps. These are full checkpoints, not LoRA adapters.
- The saved training logs record PyTorch `2.14.1+cu130` and Transformers `5.20.2`. The base model identifier is recorded, but the historical base revision is not pinned in those logs; the checkpoint hashes below identify the evaluated weights.
- The underlying source is the 2026-10-15 OFAC enhanced SDN snapshot; entities were separated into train/dev/test. See the [datasheet](../DATASHEET.md) and [challenger reproduction record](../CHALLENGER_REPRODUCE.md).

| Seed | Training triplets SHA-256 | Weight SHA-256 |
|---|---|---|
| 0 | `ab58f675df880280344cb26c9271ebc45438735a2ac874afb7887fb9e91fa106` | `cd8d0716739bbc5780dafd1e78669fe1c970e9d146c7be8c09ec7aaf5017f05b` |
| 1 | `be76d799f473231cdeb232a144ddb5426761e9e322cb2206218ec4f878b1a785` | `7615f04a252ec1b2f366c9e887bc7c3e5cfc1e4d8a62fe83ba94c513e1de3bbe` |
| 2 | `c360e3f613b42528db7c0e0e2baf9e97890acbc81212479be1cc60b93b1e1f51` | `1c8c835c57f646c550668024071fbf4bb45967ee0cec8ef06802bc259331dd93` |

All three local weight files were checked against these hashes on 2026-11-14. Their complete file hashes are also in the [supplemental freeze](../../data/results/supplemental_challengers/freeze.json).

## Evaluation

The separately authorized [supplemental held-out pass](../week7/SUPPLEMENTAL_CHALLENGERS.md) used the corrected-high panel of 2,947 noncollision negatives and the same strict 1%-FPR evaluation rule as the frozen D-028 comparison. It reported **76.9% mean attacked recall** across the three seeds (sample SD 0.9 points; range 76.0–77.8) and 96.6–97.6% clean recall. Each seed exceeded the frozen D-028 seed-0 comparator by 6.3–8.2 attacked-recall points; the paired entity-cluster intervals are in the report. No test-best seed was chosen.

In the [matched deployed warm dev load](../week10/DEPLOYED_MEASUREMENT.md), the mmBERT score-only path returned 300/300 responses at 16 concurrent clients, with p50/p99 client latency 970/1,746 ms and 9.43 completed requests/s. Its rate-based busy-window estimate was $0.0317 per 1,000 requests; this is not a Modal bill or production forecast. The endpoint's active decision remains D-028.

## Limits and release requirements

The evaluation uses synthetic attacks and owner-reviewed negative-panel corrections, not independently adjudicated customer records. Flooding and middle-name truncation remain weak. The 1%-FPR threshold is an evaluation operating point, not a deployable threshold; real prevalence, precision, and identity accuracy are unknown. The OpenSanctions pair result is an exploratory ranking check against upstream labels, not an identity-ground-truth or whole-list validation.

Publish all three seeds with their training logs, exact file hashes, scoring code revision, OFAC snapshot identifier, upstream attribution, and this limitation statement. Do not label a single seed as the selected production model. Add repository URLs, immutable revisions, and an outbound license only after release approval.

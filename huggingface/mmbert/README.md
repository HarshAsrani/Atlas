---
language: multilingual
license: apache-2.0
library_name: transformers
base_model: jhu-clsp/mmBERT-base
tags:
- name-matching
- research
---
# Atlas mmBERT name encoder

This package contains all three five-epoch checkpoints, `mmbert_base_f0` through `mmbert_base_f2`; no test-best seed was selected. These are research models, not identity verifiers or compliance systems. Atlas distributes these derived weights under Apache-2.0. The [upstream mmBERT base](https://huggingface.co/jhu-clsp/mmBERT-base) lists MIT terms; the upstream copyright and license are included.

Atlas fully fine-tuned the base with the D-028 triplet recipe for five epochs, batch 32, learning rate 2e-5, and maximum length 48. The full-list screen uses mean-pooled, normalized embeddings and token-set fusion at 0.25. The checkpoint alone is not the complete screening system. The historical base revision was not recorded; the hashes below identify the saved checkpoints. See the Atlas [white paper](https://github.com/HarshAsrani/Atlas/blob/main/WHITE_PAPER.md).

In a separately frozen supplemental held-out evaluation, three seeds averaged **76.9% attacked recall at 1% panel FPR** (SD 0.9 points, range 76.0–77.8). The 2,947-negative corrected panel differs from the original D-028 panel. These generated, owner-audited examples are not independently verified real-world identities.

| Directory | Weight SHA-256 |
|---|---|
| `mmbert_base_f0` | `cd8d0716739bbc5780dafd1e78669fe1c970e9d146c7be8c09ec7aaf5017f05b` |
| `mmbert_base_f1` | `7615f04a252ec1b2f366c9e887bc7c3e5cfc1e4d8a62fe83ba94c513e1de3bbe` |
| `mmbert_base_f2` | `1c8c835c57f646c550668024071fbf4bb45967ee0cec8ef06802bc259331dd93` |

Download the repository and use a local checkpoint subdirectory with Atlas's `atlas.encoder.load`; the root is not a single Transformers checkpoint. Atlas supplies pooling, normalization, fusion, and list scoring.

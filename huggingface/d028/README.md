---
language: multilingual
library_name: transformers
base_model: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
tags:
- name-matching
- research
---
# Atlas D-028 name encoder

Three independently trained `enc_f0`, `enc_f1`, and `enc_f2` checkpoint directories are included; no test-best seed was selected. These are research encoders, not identity verifiers or compliance systems. The outbound license for these derived weights must be selected before publication. The [upstream MiniLM model](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) is Apache-2.0; preserve its attribution and notices.

Atlas fine-tuned the base with hard-negative triplets, weak-attack oversampling, and stacked perturbations: two epochs, batch 32, learning rate 2e-5, maximum length 48. The actual screening pipeline mean-pools and normalizes embeddings, fuses cosine with a token-set score at weight 0.25, and searches primary names and strong aliases. The checkpoint alone is not the complete screen. See Atlas's [white paper](https://github.com/HarshAsrani/Atlas/blob/main/WHITE_PAPER.md) for its recipe, data, and operating-point limits.

On the original OFAC-derived corrected-high test panel, the three seeds averaged **68.4% attacked recall at 1% panel FPR**, SD 1.1 points; clean recall averaged 93.5%. The 2,951-negative panel uses owner-accepted, model-assisted audit labels; the attacks are generated. The result is not live identity accuracy or a production threshold.

| Directory | Weight SHA-256 |
|---|---|
| `enc_f0` | `c2c4d77499dddc99d9dd5e8eaa3c1e61fec86ada6460984a49effe0d36944306` |
| `enc_f1` | `344d2ab4142c157acb54fc462a4e0ee593c0284059a304d236a33ccabe9144d7` |
| `enc_f2` | `b8d9cf337875ef10cd5ea677bfd9c3a0b9f04d18055d73d088b75af706c29055` |

These are Transformers checkpoint subdirectories, not a root-level model or a complete Sentence Transformers package. Download the repository, then use the desired local subdirectory with Atlas's `atlas.encoder.load`; Atlas supplies mean pooling, normalization, and scoring. The source project and frozen reports must be released before users can reproduce the complete pipeline.

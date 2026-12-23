# Phase 2 release readiness (updated 2026-11-14)

The original Gate 3 result is frozen. Supplemental mmBERT/Qwen test scoring, the 10-row owner blind review, audit lock, and predetermined analysis are complete under D-033/D-034. See [the supplemental analysis](SUPPLEMENTAL_CHALLENGERS.md). The D-028, [mmBERT](../week12/MMBERT_MODEL_CARD_DRAFT.md), and [Qwen](../week12/QWEN_ADAPTER_CARD_DRAFT.md) cards and [second results-post draft](RESULTS_BLOG_DRAFT_V2.md) remain drafts. The owner chose to package all eight evaluated artifacts locally; the [Week 12 release inventory](../week12/RELEASE_PACKAGE.md) records the verified family archives. No weights, separate dataset package, or post have been published from this closeout.

## Verified upstream records

| Artifact | Current upstream record | Release implication |
|---|---|---|
| Frozen D-028 Sentence Transformer base | [Model card: Apache 2.0](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) | Preserve upstream attribution and license when publishing derived weights. |
| mmBERT challenger base | [Model card: MIT](https://huggingface.co/jhu-clsp/mmBERT-base) | Preserve upstream attribution and license if challenger weights are published. |
| Qwen3.5-2B adapter base | [Model card: Apache 2.0](https://huggingface.co/Qwen/Qwen3.5-2B) | Publish adapter provenance with the D-032 adopted base commit and its historical-revision limitation. |
| Sanctions-list source | [OFAC Sanctions List Service](https://ofac.treasury.gov/sanctions-list-service) makes the SDN data available for public download. [17 U.S.C. § 105](https://uscode.house.gov/view.xhtml?edition=prelim&num=0&req=granuleid%3AUSC-prelim-title17-section105) addresses U.S. government works. | Keep the snapshot date, checksum, OFAC attribution, and source limitations in the datasheet. D-035 licenses only Atlas-created material and excludes the raw OFAC files. |
| Hugging Face blog | [Current Blog Articles rules](https://huggingface.co/docs/hub/blog-articles): personal publishing requires confirmed email plus PRO or eligible Team/Enterprise access; organization publishing requires an eligible organization and role. | The owner does not have PRO yet and plans to upgrade when the article is ready. Keep drafting locally; verify confirmed email and PRO access before publication. |

## Release state and remaining decisions

1. D-035 chose Apache-2.0 for Atlas-authored software/documentation and CC BY 4.0 for specified generated benchmark material. The repository `LICENSE` and `data/LICENSE.md` record the scope. Match any later Hub release metadata to those terms and the upstream model licenses.
2. Decide which checkpoints/adapters and which name-level benchmark/audit files to publish. Each released D-028, mmBERT, or Qwen artifact needs a model card or equivalent metadata stating intended research use, benchmark limits, training recipe, matching code revision, upstream terms, and artifact hashes.
3. Finish the article locally, then have the owner activate PRO and verify confirmed email before a Hugging Face publication. The supplemental audit and analysis are locked; review the updated results draft against their report before publication.

**Reproduction limit before release:** checkpoint and adapter weight files are Git-ignored and currently available only in the local workspace. The three D-028 encoders, three mmBERT checkpoints, and both Qwen adapters match their recorded weight hashes here, but a fresh clone cannot rerun inference until these exact artifacts are archived or published. The dev challenger manifests also hash four source versions that are no longer in the current checkout or Git history; see [the reproduction guide](../CHALLENGER_REPRODUCE.md). Preserve the original dev scores and describe that source gap rather than claiming exact dev rescoring is available.

# Data

Eval and training data, generated from one public source: the US Treasury OFAC SDN list.

## Source and license

| File | What it is | Notes |
|---|---|---|
| `raw/treasury/sdn_enhanced.xml` | OFAC **enhanced XML**, data as of 2026-10-15 | **Primary and only seed source.** Retrieved 2026-10-16. 110 MB, stored with **Git LFS** (`git lfs pull` after cloning). 19,457 entities (Individual 7,516; Entity 10,040; Vessel 1,559; Aircraft 342). Per name: `isPrimary`, `isLowQuality` (OFAC's weak alias flag), alias type, scripts (Latin, Cyrillic, Arabic, Chinese, Korean, ...), and name parts (First, Middle, Last, Patronymic, Matronymic). 4,869 entities have at least one non-Latin translation. |
| `raw/treasury/sdn.csv`, `alt.csv`, `sdn_comments.csv` | Legacy OFAC CSV release, same date | Not used by the code. Latin-only. No header row; nulls are `-0-`; the main file ends with one malformed line; remarks are cut at 1,000 characters (overflow in `sdn_comments.csv`). Kept only as a cross-check for the XML. |

**Terms.** OFAC publishes the SDN list as a US government reference publication and states no license terms (see the OFAC data specification). We treat it as public domain; this is not legal advice. OFAC says the Federal Register governs if the two differ. Atlas-generated pairs, splits, training data, and audit material are offered under [CC BY 4.0](LICENSE.md), to the extent Atlas holds rights in them (D-035). This grant does not cover the raw OFAC files or public-domain source facts. Atlas software is under [Apache-2.0](../LICENSE).

**Retired source.** An earlier commit (Day 8-9) contained a copy of OpenSanctions' `targets.simple.csv` (CC BY-NC 4.0, https://www.opensanctions.org). It was used only for a one-time check that the Treasury XML is complete, then removed (D-006). No code or data in this repo depends on it. The file remains in git history, which CC BY-NC permits with attribution.

## How the seeds are read

`src/atlas/seeds.py: load_seeds()` streams the XML (about 5 s) and returns one dict per Individual (`schema="Person"`) or Entity (`"Organization"`): `id`, primary Latin `name` ("First LAST" for people), strong `aliases` (all scripts, including native-script translations), `weak_aliases` (`isLowQuality`), `name_parts`, and `native_names` (the primary name's own non-Latin translations, which OFAC files inside the primary name; see D-013). About 1,500 Arabic names arrive wrapped in invisible bidi-control characters (U+202B/U+202C); these are stripped. 17,556 seeds in the 2026-10-15 file.

## Entity-level split (`splits/split_v1.csv`)

`python scripts/make_split.py --seed 0` writes `id,split` for every seed (train / dev / test). Entities that share a normalized name or alias (strong or weak) form one cluster, and clusters are assigned whole (`src/atlas/split.py`, D-007). Same seed and same XML give a byte-identical file (checked on rerun).

| Item | Value |
|---|---|
| Entities / clusters | 17,556 / 17,374 |
| Clusters with more than one entity | 124, covering 306 entities; largest cluster 11 |
| train / dev / test | 12,289 (70.0%) / 2,634 (15.0%) / 2,633 (15.0%) |
| Native-script alias: train / dev / test | 3,358 / 748 / 732 (sum 4,838) |
| Weak alias: train / dev / test | 1,793 / 415 / 395 (sum 2,603) |
| XML SHA-256 | `50eab89b83c0c9dc2e8344792562f77bfe69c88a212b571d7ce43443de456fe1` |
| Split SHA-256 | `fbdddc58c7a9f699295c84f54edf36c4a430f171832deb8eb4a20312ec2736bf` |

## Pairs (`pairs/`, Days 12-15)

`make pairs` (or `python scripts/make_pairs.py --seed 0`) builds, from **dev seeds only**, a recall set and a negatives panel (D-007, D-014), plus a manifest. Same seed, XML and split give byte-identical files (checked on rerun). The test set was built separately and preserved for Gate 3. Full size for Gate 2: `--recall 700 --panel 3000 --tag dev`.

| File | Content |
|---|---|
| `pairs/dev_proto_recall.csv` | 200 positive pairs: 29 each for exact, transliteration, spelling_variant, alias; 28 each for native_alias, typo, partial. 1 collision |
| `pairs/dev_proto_panel.csv` | 1,000 negative names: surname_hard 150, given_hard 100, org_form_hard 150, control_person 300, control_org 300. 1 collision |
| `pairs/dev_proto_weak.csv`, `pairs/dev_proto_ambiguous.csv` | 100 weak-alias pairs (confirm-only); the colliding rows of the three sets |
| `pairs/dev_proto_manifest.json` | seed, counts, SHA-256 of the XML, split file, code files and the CSVs |
| `pairs/dev_proto_power.json` | inputs and results of the Day 14 power check (`scripts/power_check.py`) |

| Item | SHA-256 |
|---|---|
| `dev_proto_recall.csv` | `1c48b37306d61229f0bcb07cd9269c1147cc9e420fe7d2bd090da8cdefc18921` |
| `dev_proto_panel.csv` | `a644baac37a141b6ab95466cfba49a664a31b1dcbcf9629f3821052dc24839c2` |

### Full-size dev and test sets (Day 15)

`python scripts/make_pairs.py --split dev --recall 700 --panel 3000 --tag dev` and the same with `--split test --tag test`. Each split gets four files plus a manifest: `<tag>_recall.csv` (700 positives, 100 per category), `<tag>_panel.csv` (3,000 negatives), `<tag>_weak.csv` (100 weak-alias pairs, the 'confirm-only' set, D-007) and `<tag>_ambiguous.csv` (every colliding row from the other three, the 'ambiguous identity' set). Collision rows also stay in their own file, flagged, and are held out of headline numbers.

- **The test set was built once and the original Gate 3 systems were scored once** (D-007, D-028). `make_pairs.py` refuses to overwrite an existing test set; preserve these files and the frozen score manifest. A separately authorized supplemental challenger pass is recorded in `docs/CHALLENGER_REPRODUCE.md`.
- **Invariants checked at build time:** no query appears twice in the recall set; no panel name equals a recall query (the same string cannot be a positive and a negative). Day 15 found both problems in the first test build and fixed the builder.
- **Edge cases** are counted in each manifest (single-token, under 5 characters, 8 or more tokens), and **near-duplicates** (different entities, Jaro-Winkler 0.97 or more) are counted as information: dev 2, test 0.

| Set | Collisions (recall / panel / weak) | Single-token / <5 chars / 8+ tokens | `recall.csv` SHA-256 | `panel.csv` SHA-256 |
|---|---|---|---|---|
| dev | 1 / 3 / 3 | 31 / 9 / 27 | `ed5c10c07f6a881c0785db557fe42daeacad1394e6d2c2bd8d0151bbd51004c2` | `87601e03d0e566cd2407932ab4be216d46941ce9aaf5b1e450945fd5a6046897` |
| test | 0 / 1 / 2 | 30 / 6 / 25 | `7f562ca9b7cf532da6705ae261cd27d7c0cf010bb9c8c28e145b5e7a5ed8d383` | `4ca5f38b677c2efd94c28dca0a49122578ac6e2e6aafc7ecf5db6569da511c2e` |

Control names are recombined from OFAC tokens, so they are sanctions-flavoured, not real customers (D-014). Baselines screen against primary names plus strong aliases and native names (D-015). Datasheet skeleton: `docs/DATASHEET.md`.

## Dev scores, reports and the panel audit (Days 19-21)

This section describes dev scores only. The frozen original Gate 3 test analysis and hashes are in [../docs/REPRODUCE.md](../docs/REPRODUCE.md); the supplemental challenger protocol is in [../docs/CHALLENGER_REPRODUCE.md](../docs/CHALLENGER_REPRODUCE.md).

| Path | Content |
|---|---|
| `pairs/dev_attacked.csv` | the 700 recall pairs under the 12 attacks (6,897 rows), `_attacked_manifest.json` |
| `results/dev_scores_<system>.csv` | `id, kind, score` per query for jw, tokenset, encoder, qwen35_2b, gpt6_luna, each also `_norm` (normalized query) |
| `results/dev_candidates.csv` | the encoder's top 5 listed names per query; both judges score these pairs |
| `results/dev_judge_<system>_pairs.csv` | per (query, candidate) judge output; `gpt6_luna` has `yes`, `k`, `answers`, `_cost.json` |
| `results/dev_baselines*.json`, `dev_gate2_compare.json` | metrics on the original panel, the corrected panels (`_corrected_high` is the gate input, `_corrected_all` the sensitivity) and the Gate 2 comparison |
| `audit/` | the negatives-panel audit (D-023): blind sheets (`*_blind.csv`), keys (`*_key.csv`), labels (`*_labels.csv`) and the merged `dev_panel_labels.csv` (553 rows: `name_id, same_entity, confidence, source, reason`) |

**Panel labels.** The panel is negative by construction, so near-spellings of listed names slipped in: about 235 of 2,997 non-collision negatives (7.8%, `scripts/audit_estimate.py`). The corrected panel removes the confirmed ones (64 high-confidence or owner labels for the gate; 126 if every flagged one goes). The first 30 labels are the owner's; the rest are model drafts, 160 accepted by the owner and 40 never reviewed (`source` column). They are not independent human labels.

## Seed audit (Day 10)

`python scripts/seed_audit.py` (read-only). Results for the 2026-10-15 file:

- 0 duplicate ids; 0 entities with no name parts.
- 15 primary names shared by two entities (collisions). They are kept, flagged, and never split apart (D-007).
- 0 names shorter than 3 characters; 0 names without letters; 249 with a digit (`7TH OF TIR`, `OFFICE 39`); 836 with a comma (mostly organizations, `..., INC.`); 3 with a double space.
- 1,494 names with leading or trailing punctuation (mostly a trailing dot, e.g. `LTDA.`). Expected; not an error.
- 5,703 entities (32.5%) have no alias at all, so only the primary name can match them.

Defects in the perturbation code found while reviewing samples are listed in `docs/week2/DAY10_DEFECT_REVIEW.md`.

## Not for compliance use

These are research snapshots of a live, changing sanctions list. Do not use them to make real screening or compliance decisions. Consult the official OFAC lists and the Federal Register.

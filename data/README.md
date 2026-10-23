# Data

Eval and training data, generated from one public source: the US Treasury OFAC SDN list.

## Source and license

| File | What it is | Notes |
|---|---|---|
| `raw/treasury/sdn_enhanced.xml` | OFAC **enhanced XML**, data as of 2026-10-15 | **Primary and only seed source.** Retrieved 2026-10-16. 110 MB, stored with **Git LFS** (`git lfs pull` after cloning). 19,457 entities (Individual 7,516; Entity 10,040; Vessel 1,559; Aircraft 342). Per name: `isPrimary`, `isLowQuality` (OFAC's weak alias flag), alias type, scripts (Latin, Cyrillic, Arabic, Chinese, Korean, ...), and name parts (First, Middle, Last, Patronymic, Matronymic). 4,869 entities have at least one non-Latin translation. |
| `raw/treasury/sdn.csv`, `alt.csv`, `sdn_comments.csv` | Legacy OFAC CSV release, same date | Not used by the code. Latin-only. No header row; nulls are `-0-`; the main file ends with one malformed line; remarks are cut at 1,000 characters (overflow in `sdn_comments.csv`). Kept only as a cross-check for the XML. |

**Terms.** OFAC publishes the SDN list as a US government reference publication and states no license terms (see the OFAC data specification). We treat it as public domain; this is not legal advice. OFAC says the Federal Register governs if the two differ. Everything derived from this data (eval pairs, splits, generator output) can be released under a permissive license (decided by Day 30, D-006).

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

## Dev prototype pairs (`pairs/`, Days 12-14)

`make pairs` (or `python scripts/make_pairs.py --seed 0`) builds, from **dev seeds only**, a recall set and a negatives panel (D-007, D-014), plus a manifest. Same seed, XML and split give byte-identical files (checked on rerun). The test set has not been built; it is built once, later. Full size for Gate 2: `--recall 700 --panel 3000 --tag dev`.

| File | Content |
|---|---|
| `pairs/dev_proto_recall.csv` | 200 positive pairs: 29 each for exact, transliteration, spelling_variant, alias; 28 each for native_alias, typo, partial. 1 collision |
| `pairs/dev_proto_panel.csv` | 1,000 negative names: surname_hard 150, given_hard 100, org_form_hard 150, control_person 300, control_org 300. 1 collision |
| `pairs/dev_proto_manifest.json` | seed, counts, SHA-256 of the XML, split file, code files and both CSVs |
| `pairs/dev_proto_power.json` | inputs and results of the Day 14 power check (`scripts/power_check.py`) |

| Item | SHA-256 |
|---|---|
| `dev_proto_recall.csv` | `1c48b37306d61229f0bcb07cd9269c1147cc9e420fe7d2bd090da8cdefc18921` |
| `dev_proto_panel.csv` | `a644baac37a141b6ab95466cfba49a664a31b1dcbcf9629f3821052dc24839c2` |

Control names are recombined from OFAC tokens, so they are sanctions-flavoured, not real customers (D-014). Baselines screen against primary names plus strong aliases and native names (D-015). Datasheet skeleton: `docs/DATASHEET.md`.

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

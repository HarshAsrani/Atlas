# Data

Eval + training data. Generated from public lists; datasheet added in Week 2.

## Sources and licenses (read before reusing anything here)

| File | Source | Terms | Notes |
|---|---|---|---|
| `raw/opensanctions/targets.simple.csv` | [OpenSanctions](https://www.opensanctions.org) "targets.simple" (dataset: US OFAC SDN list, cleaned and merged) | **CC BY-NC 4.0** ([license](https://creativecommons.org/licenses/by-nc/4.0/)): attribution required, **non-commercial use only** | Retrieved 2026-10-16. Has header row. Merges strong and weak aliases and adds non-Latin aliases not present in the Treasury files. |
| `raw/treasury/sdn.csv` | [US Treasury OFAC](https://ofac.treasury.gov/) SDN list, legacy CSV (main table, 19,457 records) | US government publication; OFAC states no license terms. Not legal advice. | Retrieved 2026-10-16. No header row (12 columns: ent_num, SDN_Name, SDN_Type, Program, Title, Call_Sign, Vess_type, Tonnage, GRT, Vess_flag, Vess_owner, Remarks); nulls are `-0-`; entities have type `-0-`; ends with one malformed line. Weak aliases are inside Remarks as `a.k.a. '...'`. |
| `raw/treasury/alt.csv` | OFAC, same release | as above | Retrieved 2026-10-16. No header (ent_num, alt_num, alt_type, alt_name, alt_remarks). 20,196 **strong** aliases (aka 19,677, fka 502, nka 17) for 8,849 entities. Latin script only. |
| `raw/treasury/sdn_enhanced.xml` | OFAC enhanced XML, same release (as of 2026-10-15) | as above | Retrieved 2026-10-16. 110 MB, stored with **Git LFS** (`git lfs pull` after cloning). 19,457 entities (Individual 7,516, Entity 10,040, Vessel 1,559, Aircraft 342). Native-script translations: 4,869 entities have at least one non-Latin name (Cyrillic, Arabic, Chinese, Korean, ...). Per-name `isPrimary`, `isLowQuality` (OFAC weak alias), alias type and first/middle/last name parts. Proposed primary seed source (D-006). |
| `raw/treasury/sdn_comments.csv` | OFAC, same release | as above | Retrieved 2026-10-16. No header (ent_num, overflow text). 36 rows: the part of Remarks cut at 1,000 characters in `sdn.csv`. |

Not downloaded: `add.csv` (addresses, only needed for later enrichment tests).

The legacy Treasury CSVs contain no non-Latin characters; the enhanced XML does (above). Weak (`isLowQuality`) name records: 4,555 (translation level). Name-part types include First, Middle, Last, Patronymic and Matronymic (the last two for ~730 Latin American and Slavic names).

**Validation (Day 9, `scripts/validate_xml_vs_opensanctions.py`):** the XML matches 17,369 of 17,426 OpenSanctions seeds (99.7%) by primary name, has 187 Individual/Entity records OpenSanctions lacks, and contains 98.8% of OpenSanctions' aliases; the remainder are OpenSanctions' own additions. OpenSanctions is proposed to be retired after Day 10 (D-006).

## Attribution

Contains data from OpenSanctions (https://www.opensanctions.org), used under CC BY-NC 4.0.
Changes made: names and aliases are filtered to Person/Organization and used to generate perturbed query names. Derived data (eval pairs built from the OpenSanctions file) inherits **CC BY-NC 4.0**: do not use it commercially.

## Not for compliance use

These are research snapshots of live, changing sanctions lists. Do not use them to make real screening or compliance decisions. Consult the official OFAC lists and the Federal Register.

# Data

Eval + training data. Generated from public lists; datasheet added in Week 2.

## Sources and licenses (read before reusing anything here)

| File | Source | Terms | Notes |
|---|---|---|---|
| `raw/opensanctions_targets.simple.csv` | [OpenSanctions](https://www.opensanctions.org) "targets.simple" (dataset: US OFAC SDN list, cleaned and merged) | **CC BY-NC 4.0** ([license](https://creativecommons.org/licenses/by-nc/4.0/)): attribution required, **non-commercial use only** | Retrieved on or before 2026-10-17 (exact date: TODO). Adds non-Latin aliases not present in the Treasury files. |
| `raw/sdn.csv` | [US Treasury OFAC](https://ofac.treasury.gov/) SDN list (legacy CSV) | US government publication; OFAC states no license terms. Not legal advice. | No header row; nulls are `-0-`; remarks cut at 1,000 chars (full text in `sdn_comments.csv`, not yet downloaded); strong aliases are in `alt.csv` (not yet downloaded), weak aliases are in the remarks. |

## Attribution

Contains data from OpenSanctions (https://www.opensanctions.org), used under CC BY-NC 4.0.
Changes made: names and aliases are filtered to Person/Organization and used to generate perturbed query names. Derived data (eval pairs built from the OpenSanctions file) inherits **CC BY-NC 4.0**: do not use it commercially.

## Not for compliance use

These are research snapshots of live, changing sanctions lists. Do not use them to make real screening or compliance decisions. Consult the official OFAC lists and the Federal Register.

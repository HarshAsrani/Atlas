# Supplemental blind-audit label suggestions

**Status:** model draft for owner review, 2026-11-05. These suggestions use only `supplemental_test_pool_review_blind.csv` and the D-023 name-comparison rubric. The system key, panel kinds, and score files were not consulted. This file is not an owner label file and must not be used to lock the audit. The owner review template remains blank.

The same suggestions are available as a row-aligned CSV in [`supplemental_test_label_draft.csv`](supplemental_test_label_draft.csv). Review that file alongside the blind sheet; do not treat it as final labels.

`yes` means the query appears to identify the same person or organization as at least one listed candidate. `low` marks uncertainty even when the tentative answer is `no`. In particular, several rows share long given-name/patronymic sequences but differ in their final family or place name; those need careful owner judgment.

| Pool ID | Tentative same entity | Confidence | Reason for the suggestion |
|---|---|---|---|
| S001 | no | high | The closest name shares `LAGAZAURI` but has a distinct given name (`Mlado` versus `Mileri`). |
| S002 | no | low | `Khawla Barzan Ibrahim Hasan` matches one candidate, but `GHAWIL` differs from `AL-TIKRITI`. An alternate family or place name cannot be ruled out from the blind row alone. |
| S003 | no | low | `Nabil Ben Mohamed Ben Ali` matches one candidate, but the final names `MANSUR` and `BEN ATTIA` differ. Check whether either is a known alternate surname. |
| S004 | no | low | `Mile Mansur` is close to `Milad MANSOURI/MANSURI`, but both the given name and surname differ; a shortened or variant form is possible but unestablished. |
| S005 | no | low | `Sami Ben Khemais` matches one candidate, but `AOUADI` differs from `ESSID`; another candidate has additional patronymic changes. |
| S006 | no | high | `VEDERNIKOV` is shared with `Mikhail`, while the query is `Tatyana`; other Tatyana candidates have different surnames. |
| S007 | no | low | `Nabil Ben Mohamed Ben Ali` matches one candidate, but `SALVIN` differs from `BEN ATTIA`. The shared patronymic sequence warrants review. |
| S008 | no | high | Candidates match either `Milan` or `HOANG`, but none shown match both; the closest full names have distinct given names or surnames. |
| S009 | no | high | `QUINTERO MERAZ` matches a candidate, but `Jang` is distinct from `Jose Albino`; the given-name change is not a spelling variant. |
| S010 | no | low | `Bashar Sabawi Ibrahim Hasan` matches candidates with `AL-TIKRITI` or `AL-BAYJAT`, but `GHORBANIYAN` differs. Alternate family naming cannot be excluded from the blind row alone. |

The owner should inspect every row of the blind sheet, revise any suggestion as needed, and enter their own `same_entity`, `confidence`, and `reason` values in `supplemental_test_owner_review.csv`. Only that completed owner file may be locked for the supplemental analysis.

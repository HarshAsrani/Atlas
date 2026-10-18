# Week 2 backpocket TODOs

Not scheduled yet; do these before the 200-pair set is frozen (target: before Day 15 gold review).

1. **Verify the spelling_variant rewrite rules on a large sample.** So far only the listed-alias path was inspected.
   Plan: generate ~300 rule-made names (`python scripts/perturb_coverage.py --examples 300`), hand-check, drop or tighten bad rules.
   Finding already (Day 9, seed 0): the given-name "add a" rule makes non-names, e.g. `Dmitry` -> `Dmitrya`, `Shakeel` -> `Shakeela`. It is right for Ram/Rama but wrong for Slavic/Arabic names.
   RESOLVED for that rule: the add-"a" rule was removed (Ram -> Rama must now come from listed aliases). Other rules still need the sample check.
2. **Cross-check seeds against the Treasury `data/raw/treasury/sdn.csv`.** The OpenSanctions CSV is a cleaned copy of OFAC SDN. Check that every OpenSanctions seed we use exists in `sdn.csv` (name or a.k.a. remark), and report mismatches in the datasheet. `sdn.csv` has no header and stores aliases inside the remarks column as `a.k.a. '...'`.
3. **Similarity filter (SequenceMatcher >= 0.9)**: revisit after the gold review (see taxonomy doc, "Deferred decision").
4. **Legal-form table (`LEGAL_FORM_GROUPS`)**: add groups the coverage report shows are missing (GmbH, AG, Pte Ltd, ...).

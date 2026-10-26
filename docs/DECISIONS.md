# Atlas — Decision Log

Lightweight ADR log. Status: **Open** / **Decided**.

## D-001: Latency SLO vs LLM-judge cold starts
**Status:** Decided
**Decision:** No always-warm GPU containers (`min_containers=0` for GPU functions); no extra GPU hours spent on latency. Latency is measured and reported in separate parts instead:
- **Encoder path:** the p99 <500ms target applies here. Run the encoder on a CPU container or a scale-to-zero container, and measure it warm.
- **Judge path:** measured on a warm replica for a short benchmark window only (a burst of requests after one warm-up request), reported as its own p50/p99.
- **Cold start:** reported separately as its own number. It is not folded into p99, and the README and demo UI say so.
- The headline claim states which path each latency number refers to.
**Rationale:** Keeps idle GPU cost at zero, and reports are honest because each number is labeled. (The $500 cap mentioned originally is superseded by D-005; the no-warm-GPU rule stands.)
**Revisit if:** the demo feels unusable at cold start; consider a short keep-alive window during interviews only, with the cost logged.

## D-002: Data sources
**Status:** Decided
Public sanctions lists as seeds + programmatic perturbations + 50-pair hand-reviewed gold slice. Record terms of use in the datasheet. Source details and licenses: see D-006.

## D-003: Documentation format
**Status:** Decided
Markdown in `/docs`, version-controlled with the code.

## D-004: Timeline wording in Goal 1
**Status:** Decided
Goal 1 horizon is **16 weeks**, matching Objective 1.3. Objective 1.2 (first interview by Week 14) stays as an intermediate milestone.

## D-005: Budget
**Status:** Decided (Day 9)
No hard GPU cap for now. Spend is tracked against a plan, not limited. Planned ~115 GPU-hours (smoke tests 4, contamination probe 2, teacher traces 2, SFT exploration 15, ablations 3, 3 seeds 12, optional GRPO 25, evaluation inference 6, deploy 10, pilot 3, ~40% buffer); at roughly $2.50/h (A100-80) to $4/h (H100) that is about $290-460, plus a named API line for frontier baselines (computed when prices are checked). **Prices are from memory and unverified.** Named budget lines: extra seeds, eval inference (12 attacks x eval pairs x systems incl. frontier API), cold starts and demo hosting after Week 12. Review the ledger at every gate. "Not crazy" is the rule; if projected spend passes ~$800, stop and ask.

## D-006: Data source, licensing and release
**Status:** Decided (Day 9; owner chose a single source)
- **One source: the Treasury OFAC enhanced SDN XML** (`data/raw/treasury/sdn_enhanced.xml`, public domain, Git LFS). It has native-script names, name parts (First/Middle/Last/Patronymic/Matronymic), alias type and OFAC's weak-alias flag. The legacy Treasury CSVs are Latin-only and kept only as a cross-check; the code does not read them.
- **Retired: OpenSanctions `targets.simple.csv`** (CC BY-NC 4.0). It was used only for a one-time completeness check of the XML (the XML matched 99.7% of its 17,426 seeds, had 187 more entities, and contained 98.8% of its aliases; the remaining ~1% were OpenSanctions' own additions, not OFAC list content). It was then removed from the repo and from the pipeline. It remains in git history, which CC BY-NC permits with attribution (noted in `data/README.md`). Nothing derived from it is used. The check script was deleted with it.
- **Release:** everything we derive is from public-domain data, so it may be released under a permissive license. Planned: (1) the generator with a split manifest (ids and seeds), (2) a synthetic benchmark of fictional entities recombined from real name tokens, and (3) the Treasury-derived pairs. Final shape decided by Day 30.
- Every released artifact carries: retrieval date, source, a 'not for compliance use' notice.
- Code license (e.g. MIT) is separate from data license: Open, decide by Day 30.

## D-007: Eval design
**Status:** Decided
- **Entity-level train / dev / test split (70/15/15, seed 0) before generating anything.** Aliases of one entity stay together. Train feeds SFT and encoder training; dev feeds model selection, thresholds and the gate; test is scored once. The split file is committed.
- **Recall set** (700 pairs each for dev and test; positives-heavy) and a separate **negatives panel** (3,000 names each for dev and test) so false-positive rate at 1% is measured on at least 3,000 names. The panel includes hard negatives (same surname with a different given name, shared legal form) and random controls. Controls are not a perturbation category.
- **Collisions** (a query matching several listed entities) are kept, flagged and held out of the headline; results are always reported with and without them.
- **Weak aliases** (OFAC's `isLowQuality`; nicknames and noms-de-guerre OFAC does not expect screening on) are held out of the headline positives and reported as a separate 'confirm-only' set. (**Confirmed by the owner, Day 10.** The loader already keeps them apart in `weak_aliases`.)
- **Headline metric:** recall at fixed FPR; precision reported at a stated prevalence (precision = TPR*pi / (TPR*pi + FPR*(1-pi))), as 'alerts per 10,000 screened'. F1 is secondary.
- **Gold slice:** 50 pairs from the test set, labeled by the owner alone (no second annotator), never used for tuning or selection. Label noise is reported as unmeasured.
- **Attacks are separate code** from the pair generator, and applied only to dev/test queries. A preprocessing normalization (NFKC, zero-width strip, confusable fold) is evaluated as an on/off ablation.
- **Categories and attacks are descriptive;** any category claim needs at least 100 pairs. Frontier-API model version and date are pinned.

## D-008: Gate 2 and the Case A / Case B decision
**Status:** Decided (rules in [GATES.md](GATES.md))
One pre-registered primary comparison, a 5-point / CI-lower-bound-above-0 rule for Case A, a 3-point / CI-includes-0 rule for Case B, one 500-example pilot in the gray zone, a Day 14 power check as the only allowed threshold change, and both headlines written in advance. Case B is a legitimate publishable outcome.

**Day 14 power check (2026-10-23): thresholds unchanged.** Smallest detectable gain at the planned size (700 / 3,000, 80% power, 95% paired cluster bootstrap) is 4 points at the measured 11.1% disagreement between two matchers (3 at half, **6 at double**), redone on the alias-aware baseline of D-015; the first run on the primary-names list gave 4 / 3 / 5 and is superseded. The rule changes the thresholds only above 5, so Case A stays 5 points and Case B stays 3 points / upper bound 5. First run of this check overstated power (it fixed the number of flipped pairs, so the observed gap always equalled the tested gain); it was corrected to flip pairs at random before the result above. Details and limits: [GATES.md](GATES.md), `data/pairs/dev_proto_power.json`.

## D-009: SFT and judge design (Case A)
**Status:** Decided
- Every example: label first, then a short **rationale computed only from the pair** (normalized forms equal, scripts, token overlap, edit distance, legal-form-only difference, initials, order flip). It never sees the category, attack or label and never says 'homoglyph attack'.
- **Prove it matters:** three arms on dev, label-only vs label+rationale vs label+shuffled rationale; plus a proxy check (a tiny classifier on the rationale features alone must not nearly equal the label); optionally compare label-first and rationale-first.
- **Teacher traces only for the encoder's uncertain band:** freeze the encoder (hash in the manifest), score training examples out-of-fold by entity, define the band as ~20-30% of examples covering most encoder errors; teacher (7-8B) sees the pair only, 4 samples, majority vote, keep traces matching gold with at least 3/4 agreement, at most ~80 tokens. Unsolved examples keep the feature rationale and the share is reported.
- **Data:** about 5,000 examples from train seeds only (plan: ~1,500 perturbed positives, ~2,000 hard negatives, ~500 clean, ~1,000 band cases; adjust to be band-heavy because the judge runs only on the band). Hold out 3 of 12 attacks from training and report the generalization gap. Dedupe by normalized name across splits.
- Base-rate reweighting (importance weights or logit adjustment); threshold chosen on dev only.
- One seed while exploring, three seeds on the final config only (a named budget line). GRPO optional, killed on Day 40 if not clearly working.

## D-010: Schedule, scope extras, OSS and outreach
**Status:** Decided
- ~30 h/week; the end date floats; honest hours ledger in the plan; overflow goes to Week 13+.
- All scope extras are in, ordered by public hook and by reuse of work already underway (see the plan's hooks list). Defer order if time is short: OSS blog, HF model, dataset polish.
- **OSS is skill-first:** 3 h/week of vLLM reading from Week 4 (during the serving smoke test), candidate decision on Day 56; if no worthwhile, reproducible contribution exists, write an investigation (profiling report or reproduction) instead of forcing a PR.
- **Outreach:** README plus a blog (platform: open, decide by Week 5); eval rigor first. Applications and outreach are not counted as work hours; targeted outreach starts after blog #1.
- The five companies were reference job descriptions; the real goal is rapid improvement for similar roles (D-004's 16-week horizon stands as a soft target).

## D-011: Headline wording
**Status:** Decided
Plain-English headline (X of 100 caught, Y of 1,000 innocent flagged), latency named per path, F1 in the details only. Text in the plan.

## D-012: Open items
**Status:** Open
(a) Weak aliases (OFAC `isLowQuality`) held out of the headline positives (D-007): **confirmed by the owner, Day 10.** (b) Code license. (c) Blog platform. (d) OSS target (Gate 1 item). (e) Verify GPU prices.

## D-013: Native-script names: `transliteration` redefined, `native_alias` added (eighth category)
**Status:** Decided (owner asked for the separate category, Day 12; reliability checked first)
- **Why:** the loader pooled every non-Latin translation into `aliases`, so 437 of 4,702 "transliteration" seeds (9.3%) had only translations of a *different* alias (e.g. `Mohammad Mahdi ZAKER HOSSEIN` paired with the Arabic of `ZAKER HOSSEIN, Hamed`). OFAC groups the translations of one name inside one `<name>` element, so the grouping is exact and needs no heuristic.
- **transliteration** now uses only the primary name's own translations (`native_names`, 4,265 seeds). **native_alias** is a strong (not `isLowQuality`) non-Latin alias filed under another `<name>` (910 seeds; script mix by translation: Cyrillic 807, Arabic 259, Chinese 52, other 14). Both are label 1. `aliases` is unchanged, so the split is byte-identical.
- **Limits, stated so claims stay honest:** the label is "OFAC lists it for this entity", not "letter-for-letter". For organizations the primary-name translation is often a translation of meaning (Cyrillic check: 26% of 1,059 look like a literal transliteration, vs 100% of 1,460 persons). Report persons and organizations separately. `native_alias` is Cyrillic-heavy (about 80%), and dev has 144 seeds (58 persons, 86 organizations): above the 100-pair floor overall, below it per schema.
- The plan and taxonomy said "seven categories"; the taxonomy now lists eight. The plan and README wording now say eight (Day 12). The per-category pair counts in the plan (about 100 pairs per category at 700) now spread over eight categories: revisit at the Day 14 power check.

## D-014: Negatives panel, screening list and pair-builder choices (Days 12-14)
**Status:** Decided (items 1-3 answered by the owner, Day 12; 4-6 are build choices, open to change)
1. **Control names are recombined from OFAC tokens** (a given name from one listed person plus a surname from another; organization words from listed organizations), drawn only from the split being built and rejected if they equal any listed name or alias. No second data source (D-006). Consequence: the false-positive rate is measured on sanctions-flavoured names, which may differ from real customer names.
2. **If the power check says the smallest detectable effect is above 5 points, the Case A threshold and the Case B rules are updated by me per D-008**, logged in D-008 with the numbers.
3. **`rapidfuzz` is a core dependency** (Jaro-Winkler and Levenshtein scoring over 17,536 names). `unidecode` stays an optional extra.
4. **(Superseded by D-015.) The screening list for baseline 0 is the primary names of the whole list** (the `list_name` of a pair, D-007), not the aliases. A query's score is its best match. So the three categories made of listed aliases (alias, native_alias, transliteration) are not trivial string matches.
5. **Recall set = positives only**, equal quota per category (the seven categories of `perturb.CATEGORIES`). `common_name_fp` queries live in the negatives panel as the `given_hard` kind.
6. **Panel mix:** 15% `surname_hard`, 10% `given_hard`, 15% `org_form_hard`, 30% `control_person`, 30% `control_org`. Collisions are flagged and held out of headline numbers.

## D-015: Baseline 0 screens primary names plus aliases (supersedes D-014 item 4)
**Status:** Decided (owner approved after the Day 14 council review, 2026-10-23). The judge-score item below was confirmed by the owner on 2026-10-23, with a request to keep watching its limits.
- **Change.** The screening list, for every system, is each entity's primary name plus its strong aliases and native-script names (`screening_list`). Weak aliases stay out (D-007). Real screening lists carry aliases, and under the D-014 list three of seven categories (alias, native_alias, transliteration) were 0% for Jaro-Winkler by construction.
- **Measured on the dev prototype** (Jaro-Winkler, recall at 1% FPR): 35.2% with primary names only, **79.4%** with aliases. Per category, primary-only then with aliases: exact 100 / 100; transliteration 0 / 100; alias 0 / 100; native_alias 0 / 100; spelling_variant 57 / 71; typo 75 / 68; partial 14 / 14. About 44 points of the apparent headroom came from the list, not from any model.
- **Same list for all systems** (baselines, encoder, judge, router): no system gets a lookup the others lack.
- **Pre-registration.** No Gate 2 score existed when this was decided. The only looks were Jaro-Winkler on the 199-pair dev prototype and the power check. The change was prompted by that prototype result and by the council review, and is logged here before any Gate 2 number. The Gate 2 rules are unchanged: thresholds, the primary comparison, pooled over attacked dev positives with an equal quota per category (D-014 item 5). One pre-declared sensitivity is added: the same comparison on spelling_variant, typo and partial only, reported but not a gate input (it removes the three categories that are near-exact lookups on clean queries).
- **Primary-names-only list = list-coverage ablation.** Run once on the final systems on dev, and on test in the single scoring pass, as a labelled secondary result; not at every step. In that mode only transliteration asks a model something a lookup cannot (cross-script knowledge); alias and native_alias would measure memorisation of the list.
- **Power check redone** on the new baseline: smallest detectable gain 4 points (3 at half the measured disagreement, 6 at double); details in [GATES.md](GATES.md) and D-008. It is still a clean-query pilot; rerun it once the attacks exist (Day 17-18) and again with the real encoder.
- **Wording.** Until the 12 attacks exist and are scored, interim documents say "perturbed forms of listed names", not "disguised names".
- **Decided: the judge's score for recall at a fixed FPR.** Local models: the log-odds of "same entity" at the answer token (logit of the yes variants minus logit of the no variants; rank-equivalent to P(yes) but it does not saturate at 1.0). API models: logprobs where offered; otherwise the vote share over k samples at a fixed temperature (k=5 to start); verbalised confidence only as a labelled last resort (watch item 6). The router reports the score of the layer that decided, band edges chosen on dev. Ranking uses the score only.
- **Watch list for that score (owner asked to keep an eye on it).** Known limits and what would make me reopen the choice:
  1. *Ties near the threshold.* Overconfident or SFT-tuned models bunch scores at the extremes, and API verbalised confidence takes few values (0.9, 0.95). At Gate 2, report how many negatives share the threshold score, and recall under the best and worst tie-break (strict `>` is the conservative one already used). Reopen if the best and worst recall differ by more than 2 points, or more than 10% of positives share one score.
  2. *Mixed scales in the cascade.* The encoder's score and the judge's log-odds are not on one scale, so a single ranking across layers can be distorted at the band edges. Fit a monotone calibration per layer on out-of-fold train scores (not on dev, which would flatter the gate) before ranking. Reopen if the routed ROC shows a visible step at the band edge.
  3. *Prompt and format sensitivity.* Log-odds depend on the exact wording and on the yes/no token variants ("Yes", " yes"). Fix the prompt before dev scoring and sum the variants; with the label-first design (D-009) the answer token is first, so the score is not conditioned on a generated rationale.
  4. *Not comparable across models.* Verbalised or API confidence is not a probability. Compare models only through recall at the fixed FPR, never through raw scores.
  5. *Run-to-run noise.* Logits at temperature 0 are repeatable up to GPU nondeterminism; record the batch size and library versions in the manifest.
  6. *Verbalised confidence is not a measured confidence (added 2026-10-23 at the owner's request).* A model's stated "0.9" is generated text: it clusters on round values (ties at the threshold), tends to be overconfident, moves with prompt wording, and can follow the label the model chose rather than the strength of the evidence. So it is not the default for API models. Use it only if no logprobs are offered and the vote share is unaffordable, label the result "ordinal, uncalibrated", and require first: at least 10 distinct values over the dev items, and a rank correlation of at least 0.8 between two rewordings of the prompt. Also check on dev that it separates the judge's own right from wrong answers better than chance (AUROC clearly above 0.5). If it fails any check, report the API model at its single hard-label operating point (TPR and FPR) beside the curves, not on them. Vote share has its own limit: k+1 distinct values and about k times the cost, so budget it in the Day 20 cost log.
  If 1 or 2 triggers, the fallback is the vote-share option (k samples), which needs a D-008 note because it changes how the judge is scored.
- **Power rerun is a Gate 2 prerequisite.** Rerun `scripts/power_check.py` with attacked queries and the real encoder on Day 19, before Gate 2 is read; if the smallest detectable gain is above 5, the D-008 rule is applied first. Logged in GATES.md and WEEK03.md.

## D-016: Week 3 build choices (Days 15-19)
**Status:** Decided (build choices; open to change except where an owner answer is noted)
**Day 15: full-size sets**
1. **Dev and test sets are built at full size** (700 pairs, 100 per category; 3,000 panel names) with the same script and seed. **The test set is built once and not scored**; `make_pairs.py` refuses to overwrite it. Owner approved starting Days 15-19, 2026-10-23.
2. **Two builder defects fixed** (found by running the first test build): a query could appear twice in the recall set, and a panel name could equal a recall query (the same string both positive and negative). The builder now takes one pair per query string and the panel avoids all recall queries; the script stops if either invariant breaks. The Day 12 prototype files were unaffected (byte-identical).
3. **Separate sets, built per split:** `weak` (100 weak-alias pairs, the 'confirm-only' set of D-007) and `ambiguous` (every colliding row). Collisions also stay flagged in their own file and are held out of headline numbers.
4. **Edge cases** (single-token, under 5 characters, 8+ tokens) are counted in the manifest so results can be sliced; they are not removed. **Near-duplicates** across entities (Jaro-Winkler 0.97+) are counted as information only (dev 2, test 0); they are legitimate pairs of similar-looking different entities.
**Day 16: gold slice**
5. **Gold slice = 50 pairs from the test set, labels blank, for the owner:** 5 positives per category (35) and 3 negatives per panel kind (15), collisions excluded, shuffled, category and generator label hidden (`data/gold/gold_slice.csv`; instructions in `data/gold/LABELING.md`). Negatives are included so label noise is measured on both sides. The key is rebuilt from the same seed by `scripts/gold_report.py`, so the slice and the key are never stored together. Built once; the script refuses to overwrite it.
6. **The similarity-filter revisit is blocked on the owner's labels, and has a conflict to settle.** WEEK03 Day 16 says to revisit the filter (`SequenceMatcher` at 0.9 vs Levenshtein) "using gold results", but D-007 says the gold slice is never used for tuning or selection. Proposed reading, to confirm when labels exist: use the gold slice only to **diagnose** (how many labelled alias and spelling_variant pairs are wrong, and whether the filter is the cause). Any actual change to the filter is chosen and checked on **dev**, not on the gold slice; if more labelled pairs are needed for that, the owner labels a small separate dev sample.
**Days 17-18: attacks**
7. **Location.** The 12 attacks and `normalize` live in `src/atlas/attacks.py`, not `eval/attacks/` as WEEK03 says: it keeps them importable and tested like all other code, and still separate from the pair generator (`perturb.py`, `pairs.py`). `scripts/make_attacked.py` applies them.
8. **Contract and definitions.** An attack takes a query string and returns `(attacked, detail)` or `None` (not applicable, or no change); randomness only from `rng_for`. They are generic (they cannot tell a person from an organization) and use cues in the text. The plan names the 12 but only defines some; my definitions: *homoglyph* 1-3 Latin letters to Cyrillic or Greek lookalikes; *zero_width* 1-3 invisible characters inside the name; *unicode_norm* fullwidth or math-bold letters, or decomposed accents (all undone by NFKC); *translit_collapse* a lossy romanization (strip diacritics, collapse sh/ch/kh/zh/ts, or drop a long word's inner vowels); *reorder* swap first and last, move the last to the front, or "Last, rest"; *middle_truncation* drop the middle tokens or shorten them to initials; *affix_strip* remove a particle (Al-, bin), honorific, generational suffix or legal form; *phonetic* 1-3 sound-alike substitutions (ph/f, c/k, z/s, ee/i, doubled letters); *abbreviation* shorten words (International to Intl) or the first name to an initial; *legal_suffix* add a legal-entity word; *flooding* add 2-4 very common name words at the front or back; *inversion* reverse the whole name ("Bank of Alpha" to "Alpha Bank"), which is stronger than *reorder* (my reading of "ordered-pair inversion", which the plan does not define).
9. **Held out of SFT and encoder training: homoglyph, phonetic, flooding** (owner chose "one per family, siblings in training", 2026-10-23). Their training-side siblings: zero_width and unicode_norm; translit_collapse; legal_suffix. The gap between held-out and trained attacks is reported (D-009).
10. **What is attacked.** Each recall pair is attacked by every attack that applies to it (dev: 700 pairs give 6,897 attacked rows). The Gate 2 primary comparison pools these attacked positives. **The negatives panel is not attacked: the false-positive threshold is set on clean names.** An attacked-panel false-positive check is a Week 9 item. The attacked test set is built once, like the test set.
11. **The defence, `normalize`:** NFKC, zero-width strip, confusable fold, evaluated as an on/off ablation (D-007). It folds lookalikes only inside a token that mixes Latin with Cyrillic or Greek, so real Russian or Greek names are left alone, and it keeps a zero-width non-joiner between two Arabic letters (real Persian spelling). Known limit: a token disguised entirely in lookalikes looks like genuine Cyrillic and is missed. By construction it undoes zero_width, unicode_norm and homoglyph (a tested property); it does nothing against the other nine.
12. **Coverage on dev** (pairs the attack applies to, of 700): homoglyph 500 (non-Latin queries have no Latin letters to swap), zero_width 700, unicode_norm 583, translit_collapse 564, reorder 669, middle_truncation 518, affix_strip 209, phonetic 474, abbreviation 611, legal_suffix 700, flooding 700, inversion 669. affix_strip is thin (209); extend its word lists if a per-attack claim needs more.
**Day 19: baselines and the encoder**
13. **Baselines scored on dev** (`scripts/score_systems.py`, `report_baselines.py`): Jaro-Winkler (baseline 0) and token-set, each with `normalize` off and on, against the alias-aware list (D-015). The threshold is set on the clean panel (item 10). Reported: clean and attacked-pooled recall with 2,000-replicate cluster-bootstrap intervals, recall per attack and per category, the tie check (strict vs randomized-tie recall, D-015 watch item 1), and the paired effect of `normalize`. Results: `docs/week3/DAY19_BASELINES.md`.
14. **Decided (owner confirmed 2026-10-26): what "Jaro-Winkler" means as the Gate 2 comparator.** `normalize` is a large free gain for a string matcher, so a comparator without it would be a strawman. Proposal: the pre-registered "better of {Jaro-Winkler, encoder}" means each system at its better of `normalize` off and on, chosen on dev; the judge variants likewise get `normalize` off or on; all differences are paired. This tightens the comparator (harder for the judge). 
15. **Encoder (baseline 1)**, trained by the owner on a Mac, not in this sandbox: `paraphrase-multilingual-MiniLM-L12-v2` (118M parameters), fine-tuned on 36,851 triplets from train entities only (2 clean perturbed queries and 1 attacked query per entity; the nine non-held-out attacks; positive = the primary name; hard negative = the most similar primary name of a different name cluster), contrastive loss with in-batch and hard negatives, batch 128, learning rate 2e-5, 2 epochs, scale 20. A candidate whose text equals the anchor's positive is masked (no false negatives). A query's score is its best cosine to any listed string. Weights are git-ignored and shared through Hugging Face (`docs/TRAIN_ENCODER.md`); the weights SHA-256 goes in `train_log.json`.
16. **Power rerun.** `power_check.py --systems A,B` pilots on A's attacked-positive scores and the clean panel, with disagreement measured between A and B. An interim run with two string systems is in `docs/week3/DAY19_BASELINES.md`; the run that counts uses the real encoder as B (and the better baseline as A) and is a Gate 2 prerequisite (GATES.md).

## D-017: The encoder lowercases queries and list before scoring (2026-10-23)
Status: Decided (owner agreed). Found on the first encoder dev scores: 52 of 52 character-identical "exact" queries passed, but only 5 of 48 that differed from the listed name in case (queries are lowercase, listed names are not) did, so exact recall was 57%. The encoder's tokenizer is case-sensitive; the string baselines already lowercase both sides. Change: `score_systems.py` applies `casefold()` to the queries and the listed strings for `encoder` and `encoder_norm` (after `normalize` when it is on). No retraining; lowercase is in the training distribution (generated queries are lowercase). Dev-only preprocessing, no test or gold use. The unfolded scores (encoder 44.4 / 53.0 attacked, exact 57%) are superseded and not used for Gate 2. A power run on them (jw_norm vs encoder_norm, disagreement 38.2%) gave a smallest detectable gain of 6 points (5 at half, 8 at double), above 5: if that survives the folded rescore, the D-008 rule moves the Case A threshold to the new value. The rerun that counts waits for the folded scores. Re-score on the Mac: `python scripts/score_systems.py --tag dev --systems "" --encoder models/encoder_v1`.

Result (folded scores pushed 2026-10-23): exact recall 100%; encoder + normalize attacked 52.6% (49.7-56.1); power rerun (jw_norm vs encoder_norm, disagreement 35.7%) gives a smallest detectable gain of 6 points. Proxy pair, so D-008 is applied on Day 21 with the encoder as pilot and the best judge as second system.

## D-018: Gate 1 leftovers dropped; gold slice read; Day 20 uses the OpenAI API (2026-10-26)
Status: Decided (owner).
1. **Gate 1 leftovers relaxed:** the OSS target and Modal billing evidence no longer block anything (they were "considered" items, D-010 keeps the investigation route).
2. **Gold slice labelled by the owner** (labels `1`/`0` plus a free-text note; `gold.LABELS` now accepts both forms). Agreement with the generator 43 of 50 (86%, Wilson 74-93%); report in `docs/week3/GOLD_REPORT.md`. The slice is diagnostic only (D-007). D-016 item 6 (gold diagnoses, dev tunes) stands as written.
3. **Baseline 3 is the OpenAI API, model `gpt-6-luna`** (owner's choice; the exact model id and snapshot date are pinned in the run log when first called). Key as environment secret `OPENAI_API_KEY`; host `api.openai.com` allowed in the environment's network settings. Weights are shared through the Hugging Face Hub.

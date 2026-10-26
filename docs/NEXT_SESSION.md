# Next session: start here (Day 20 continued: the OpenAI baseline, then Day 21)

Branch: `claude/exciting-gauss-ri8t02` (the designated branch; `main` is merged into it). Read, in order: `CLAUDE.md` (auto-loaded), this file, `docs/CODE_STATUS.md`, `docs/GATES.md` (including the "Locked on Day 14" block), `docs/DECISIONS.md` (D-015 and D-016 for the judge score, D-017 to D-021 for what changed since), `docs/week3/DAY19_BASELINES.md`, `docs/RUN_JUDGE.md`, `src/atlas/judge.py`, `scripts/score_judge.py`. Skip everything else until needed.

## First commands
```
git pull origin claude/exciting-gauss-ri8t02 && git lfs pull   # sdn_enhanced.xml is Git LFS (110 MB)
pip install -e ".[dev,analysis]" && python -m pytest -q          # expect 104 passing, no LFS needed
python scripts/perturb_coverage.py --seed 0                      # needs the XML; ~10 s; expect 17,556 seeds
echo ${OPENAI_API_KEY:+key is set}                               # never print the key itself
curl -sS -m 15 -o /dev/null -w "%{http_code}\n" https://api.openai.com/v1/models   # 401 = host reachable (no key sent); 403 from the proxy = host not allowed
```
If the key is not set or the host is refused, stop and tell the owner: environment menu (title bar) -> Edit -> Network secrets (or an environment variable) named `OPENAI_API_KEY`, and `api.openai.com` under Allowed domains; a new session picks both up. Never ask for the key in chat, never print or log it, never write it to a file.

## Where we are (Day 20, dev only)
- **Done and pushed:** sets, 12 attacks and `normalize`, gold slice read (86% agreement, `docs/week3/GOLD_REPORT.md`), baselines 0 and 1 on dev, the Qwen3.5-2B judge code (`src/atlas/judge.py`, `make_candidates.py`, `score_judge.py`, `modal_judge.py`, `probe_judge.py`, `profile_judge.py`), `data/results/dev_candidates.csv` (the encoder's 5 best listed strings per query, normalized and lowercased queries).
- **Comparator (D-016 item 14, D-017):** encoder + `normalize`, lowercased: clean 84.4, attacked 52.6 (49.7-56.1). Jaro-Winkler + normalize 33.9.
- **Qwen3.5-2B zero-shot judge (baseline 2):** first dev run (bf16 logits) clean 28.2, attacked 22.4, normalize -2.0. The probe showed the readout works (Yes/No carry 99.6% of the probability) and the model hedges (P(Yes) 0.75-0.8 even for identical names): the result stands (D-021). It was scored with bf16 logits on a 0.125 grid (16 ties at the threshold); **the owner is rerunning it with the fp32 fix** (`modal run scripts/modal_judge.py --batch 8 --fresh`, then `--normalize --fresh`) and will push `data/results/dev_scores_qwen35_2b*.csv` and `dev_judge_qwen35_2b*_pairs.csv`. `report_baselines.py` already includes the `qwen35_2b` systems.
- **Shortlist ceiling:** the encoder's top-5 holds the target's exact listed string for 72.8% of clean and 72.3% of attacked positives (alias-type positives are undercounted by this check: compute it at entity level). Every judge number is reported next to it (D-020 item 2).
- **Power:** smallest detectable gain 6 points on the proxy pair (Jaro-Winkler + normalize vs encoder + normalize, disagreement 35.7%); the D-008 rule is applied on Day 21 with the encoder as the pilot and the best judge as the second system.
- **Gate 2 outlook:** a zero-shot 2B judge is far below the encoder, so Case A can only come from the API model; otherwise Case B or the pre-registered gray-zone pilot (500 examples, LoRA, ~3 h). Do not change the gate; any change needs its own DECISIONS entry.

## Task 1: baseline 3, the OpenAI API judge (owner's choice: model `gpt-6-luna`, D-018)
Build it the same way as baseline 2, so the two are comparable:
1. **Verify the model first.** List models (`GET /v1/models`) and confirm the exact id `gpt-6-luna` exists for the key; I could not verify it. Record the exact model id and snapshot or date returned by the API, and the date of the run, in the run log (the gate requires the version and date pinned). If the id does not exist, ask the owner; do not substitute a model.
2. **Same inputs:** `dev_candidates.csv` (k = 5) and the dev pair files; the same prompt as the local judge (`atlas.judge.messages`, system + user, answer "Yes or No"). The prompt is frozen: no tuning on dev (D-021). Query text is `normalize`d for the `_norm` variant; as in `score_judge.py`, reuse the raw score for pairs whose query `normalize` leaves unchanged (83% on dev), so run the raw variant first.
3. **Score = log-odds of "same entity" (D-015):** request `logprobs` with `top_logprobs`, temperature 0, one output token (`max_tokens` or `max_completion_tokens`, whichever the model takes); score = log-sum-exp of the logprobs of the "Yes" variants (`Yes`, `YES`, `yes`, with or without a leading space) minus the same for "No". If the model does not return logprobs (reasoning models often do not): ask the owner before using the fallback, vote share over k samples (cost x k), and only as a last resort verbalised confidence, labelled as such with the D-015 item 6 checks. For a reasoning model set the lowest reasoning effort.
4. **Client:** `httpx` (already a dependency; no new dependency, no SDK), async with a concurrency limit (start at 16), retries with backoff on 429 and 5xx, per-request timeout. Resumable like `score_judge.py` (append every chunk to `data/results/dev_judge_<name>[_norm]_pairs.csv`, skip finished pairs, `--fresh`, `--limit`), a `tqdm` progress bar, and the same outputs: `dev_judge_<name>_pairs.csv` and `dev_scores_<name>[_norm].csv` (id, kind, score = best pair score per query). Use `gpt6_luna` as `<name>`; add it to the system list in `scripts/report_baselines.py` (and the normalize ablation loop).
5. **Cost and consent:** log input and output tokens and the cost per run (a small JSON next to the scores). Run a 200-pair trial first, extrapolate (about 53,000 pairs raw plus about 9,000 normalized), **tell the owner the estimate and get a go-ahead before the full run**; add a `--max-cost` guard. Never send test-set or gold-slice names to the API (dev only, public OFAC names).
6. **Tests:** unit tests with mocked responses (no network): logprob parsing into a score (variants, missing token, no logprobs), the retry and resume logic. Keep `ruff` clean; coverage >= 80% on core modules.
7. Write the result into `docs/week3/DAY20_BASELINES.md` (new file: baseline 2 and 3 tables, shortlist ceiling, cost) and update `CODE_STATUS.md`, `DECISIONS.md` (a D-022 for the API baseline: model id, date, score definition, cost).

## Task 2: Day 21, metrics and the Gate 2 decision (needs both judges scored)
- `python scripts/report_baselines.py --tag dev` (about 5 min, run in the background): tables with intervals, ties (strict vs randomized-tie recall), per-attack and per-category (descriptive), the normalize ablation, shortlist ceiling, and the spelling/typo/partial sensitivity (D-015).
- **Power rerun with the real pair:** `python scripts/power_check.py --tag dev --systems encoder_norm,<best judge, norm or not as chosen on dev>` (about 25 min, background). If the smallest detectable gain is above 5 points, apply the D-008 rule (new Case A threshold, Case B scales) and log it in D-008's note before reading the comparison.
- **Primary comparison:** best judge variant vs the better of {Jaro-Winkler, encoder}, each at its better of `normalize` off/on (decided on dev, D-016 item 14), pooled over attacked dev positives, paired cluster bootstrap. Apply the Case A / Case B / gray-zone table as pre-registered. Add the judge-on-gold-shortlist control (target always in the five) to separate judge skill from retrieval.
- Pareto (cost vs recall), alerts per 10,000 screened, and the Gate 2 write-up; then rewrite this file for Day 22.

## Waiting on the owner
1. The fp32 rerun of the Qwen judge (in progress on the owner's side) and its push.
2. `OPENAI_API_KEY` as an environment secret and `api.openai.com` in the network allowlist (see First commands).
3. Go-ahead on the API cost estimate (after the trial).
4. Optional: retrain the encoder on lowercase training texts (D-017; only if typos matter); upload the encoder weights to the Hugging Face Hub (`docs/TRAIN_ENCODER.md`) with `HF_TOKEN` as a secret; in the sandbox, weight downloads also need the Hugging Face file hosts (`*.hf.co`) allowed.
5. D-016 item 6 (gold results diagnose, dev tunes) is still unconfirmed by the owner; the Case B 3-point band stays as pre-registered unless told otherwise.
6. Later (by Day 30): code license, blog platform, GPU price check.

## Suggested first prompt for the next session
> Read `docs/NEXT_SESSION.md` and the files it lists, run the first commands, and tell me whether the OpenAI key is set and `api.openai.com` is reachable (do not print the key). Then build baseline 3, the OpenAI judge (`gpt-6-luna`), exactly as Task 1 describes: verify the model id, write the client and tests, run a 200-pair trial, and show me the cost estimate before any full run. Keep ponytail mode, commit and push to the designated branch, and ask me wherever you need my input.

## Gotchas
- Parsing the 110 MB XML takes about 5 s per `load_seeds()` call; unit tests use a tiny synthetic XML and need no Git LFS.
- `report_baselines.py` ~5 min, `power_check.py --systems` ~25 min, `score_systems.py` ~14 min: run them in the background.
- `pkill -f <name>` kills your own shell when the command line contains that name; look up the PID with `pgrep -af "scripts/name[.]py"` and kill by PID.
- The sandbox cannot download Hugging Face weights (file hosts blocked) and has no `modal`; GPU runs are on the owner's Mac or Modal.
- `python -m pytest` runs with coverage on by default (`pyproject.toml`).
- Ponytail: smallest complete change, no new abstractions beyond what the task needs; comments say why, not what.
- Do not rerun the design councils; their conclusions are in DECISIONS.md (D-020, D-021 hold the latest).
- Keep `docs/CODE_STATUS.md` current with every code change (rows, flowcharts, test count).

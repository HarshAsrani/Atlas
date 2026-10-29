"""Score the encoder's shortlist with the OpenAI API judge by vote share (baseline 3, D-018, D-022).

Run:  add OPENAI_API_KEY to the repo-root .env, then run
      python scripts/score_api_judge.py [--tag dev] [--model gpt-6-luna]
        [--k 5] [--normalize] [--limit N] [--concurrency 16] [--max-cost 20] [--fresh]
Input:  data/results/<tag>_candidates.csv (scripts/make_candidates.py) and the dev pair files.
Output: data/results/<tag>_judge_gpt6_luna[_norm]_pairs.csv (one row per query and candidate:
        yes votes out of k and the k answers; appended per chunk, so an interrupted run resumes),
        <tag>_judge_gpt6_luna[_norm]_cost.json (calls, tokens, cost estimate, served model), and
        <tag>_scores_gpt6_luna[_norm].csv (id, kind, score = best pair score per query).
Score = yes votes / k at the default temperature (D-022). Unparseable answers count as No.
Dev only: the test set and the gold slice are never sent to the API.
"""

import argparse
import asyncio
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

from atlas.api_judge import api_votes, cost_usd
from atlas.attacks import normalize
from atlas.config import OPENAI_API_KEY
from atlas.judge import best_per_query

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev")
p.add_argument("--model", default="gpt-6-luna")
p.add_argument("--k", type=int, default=5, help="samples per pair")
p.add_argument("--normalize", action="store_true")
p.add_argument("--limit", type=int, help="score only the first N candidate pairs (a trial)")
p.add_argument("--concurrency", type=int, default=16)
p.add_argument("--max-cost", type=float, default=20.0, help="stop when the estimate passes, USD")
p.add_argument("--fresh", action="store_true", help="ignore and overwrite earlier pair answers")
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--out-dir", default="data/results")
args = p.parse_args()

if not OPENAI_API_KEY:
    raise SystemExit("OPENAI_API_KEY is not set; copy .env.example to .env and add your key")

out = Path(args.out_dir)
name = "gpt6_luna" + ("_norm" if args.normalize else "")
pairs_path = out / f"{args.tag}_judge_{name}_pairs.csv"
cost_path = out / f"{args.tag}_judge_{name}_cost.json"
scores_path = out / f"{args.tag}_scores_{name}.csv"

queries = {}
for file, idc, qc, kind in [
    ("recall", "pair_id", "query", "clean"),
    ("attacked", "attacked_id", "query_attacked", "attacked"),
    ("panel", "name_id", "query", "neg"),
]:
    with open(Path(args.pairs_dir) / f"{args.tag}_{file}.csv", newline="") as f:
        queries |= {r[idc]: (kind, r[qc]) for r in csv.DictReader(f)}
with open(out / f"{args.tag}_candidates.csv", newline="") as f:
    cands = list(csv.DictReader(f))[: args.limit]

shown = normalize if args.normalize else str
if args.fresh:
    pairs_path.unlink(missing_ok=True)
    cost_path.unlink(missing_ok=True)


def text(qid: str) -> str:
    return shown(queries[qid][1])


FIELDS = ["id", "rank", "yes", "k", "unparseable", "answers"]
done: dict[tuple[str, str], str] = {}  # (id, rank) -> yes votes, as written
if pairs_path.exists() and pairs_path.stat().st_size:
    with open(pairs_path, newline="") as f:
        done = {(r["id"], r["rank"]): r["yes"] for r in csv.DictReader(f) if r["k"] == str(args.k)}
if args.normalize:  # an unchanged query is the same prompt: reuse the raw run's votes
    raw_path = Path(str(pairs_path).replace("_norm_pairs", "_pairs"))
    if raw_path.exists():
        with open(raw_path, newline="") as f:
            raw = {
                (r["id"], r["rank"]): r["yes"] for r in csv.DictReader(f) if r["k"] == str(args.k)
            }
        reused = {
            (c["id"], c["rank"]): raw[c["id"], c["rank"]]
            for c in cands
            if (c["id"], c["rank"]) in raw and shown(queries[c["id"]][1]) == queries[c["id"]][1]
        }
        done = reused | done
        print(f"{len(reused)} pairs reused from the raw run (normalize left the query unchanged)")
todo = [c for c in cands if (c["id"], c["rank"]) not in done]
print(f"{len(cands)} pairs, {len(done)} done, {len(todo)} to score with {args.model}, k={args.k}")


async def run(todo: list[dict]) -> dict:
    sem = asyncio.Semaphore(args.concurrency)
    spent = {"calls": 0, "prompt": 0, "completion": 0, "served": set()}
    new = not pairs_path.exists() or pairs_path.stat().st_size == 0
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}"}
    f = open(pairs_path, "a", newline="")  # noqa: SIM115 (closed after the client)
    async with httpx.AsyncClient(timeout=60, headers=headers) as client:

        async def one(c):
            async with sem:
                return c, await api_votes(client, args.model, text(c["id"]), c["candidate"], args.k)

        w = csv.writer(f)
        if new:
            w.writerow(FIELDS)
        done_n = 0
        for i in range(0, len(todo), 64):
            chunk = todo[i : i + 64]
            for c, r in await asyncio.gather(*(one(c) for c in chunk)):
                w.writerow(
                    [
                        c["id"],
                        c["rank"],
                        r["yes"],
                        args.k,
                        r["unparseable"],
                        json.dumps(r["answers"]),
                    ]
                )
                done[(c["id"], c["rank"])] = str(r["yes"])
                spent["calls"] += 1
                spent["prompt"] += r["prompt_tokens"]
                spent["completion"] += r["completion_tokens"]
                spent["served"].add(r["served_model"])
            f.flush()
            done_n += len(chunk)
            est = cost_usd(spent["prompt"], spent["completion"])
            print(f"{done_n}/{len(todo)} pairs, est. ${est:.4f}", flush=True)
            if est > args.max_cost:
                print(f"stopped: estimate passed --max-cost {args.max_cost} USD; rerun to resume")
                break
    f.close()
    return spent


spent = {"calls": 0, "prompt": 0, "completion": 0, "served": set()}
if todo:
    spent = asyncio.run(run(todo))

with open(pairs_path, newline="") as f:
    rows = list(csv.DictReader(f))
cost = {
    "model_requested": args.model,
    "served_models": sorted(spent["served"]),
    "k": args.k,
    "reasoning_effort": "none",
    "started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "calls_this_run": spent["calls"],
    "prompt_tokens_this_run": spent["prompt"],
    "completion_tokens_this_run": spent["completion"],
    "cost_usd_estimate_this_run": round(cost_usd(spent["prompt"], spent["completion"]), 6),
    "cost_note": "third-party list price, confirmed by the owner (atlas/api_judge.py)",
    "pairs_in_file": len(rows),
    "unparseable_samples_in_file": sum(int(r["unparseable"]) for r in rows),
}
with open(cost_path, "w") as f:
    json.dump(cost, f, indent=2)
    f.write("\n")
print(json.dumps(cost, indent=2))

if len(done) < len(cands):
    raise SystemExit(f"{len(cands) - len(done)} pairs not scored yet; rerun to resume")
best = best_per_query([(i, int(v) / args.k) for (i, _), v in done.items() if i in queries])
with open(scores_path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "kind", "score"])
    w.writerows((i, queries[i][0], f"{s:.4f}") for i, s in best.items())
print(f"{len(best)} queries -> {scores_path}")

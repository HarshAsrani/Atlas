"""Sanity controls for the OpenAI judge (D-022), dev only: identical, unrelated and swapped pairs.

Run:  add OPENAI_API_KEY to the repo-root .env, then python scripts/judge_sanity.py [--k 5] [--n 100]
Output: data/results/dev_judge_sanity.csv (one row per call) and a printed summary.
Identical pairs should be Yes almost always. Unrelated pairs (different entities, no shared
word) should be Yes rarely. The swap check asks the same pair with query and listed name
exchanged. Uses the frozen prompt (atlas.judge.messages) and the same k as the real run.
Dev pairs only; the test set and gold slice are never sent.
"""

import argparse
import asyncio
import csv
import re

import httpx

from atlas.api_judge import api_votes, cost_usd
from atlas.config import OPENAI_API_KEY
from atlas.seeds import rng_for

p = argparse.ArgumentParser()
p.add_argument("--k", type=int, default=5)
p.add_argument("--n", type=int, default=100, help="pairs per control")
p.add_argument("--model", default="gpt-6-luna")
p.add_argument("--seed", type=int, default=0)
p.add_argument("--out", default="data/results/dev_judge_sanity.csv")
args = p.parse_args()

if not OPENAI_API_KEY:
    raise SystemExit("OPENAI_API_KEY is not set; copy .env.example to .env and add your key")

rows = list(csv.DictReader(open("data/pairs/dev_recall.csv", newline="")))
tokens = lambda s: set(re.findall(r"\w+", s.casefold()))  # noqa: E731

jobs = []  # (control, query, listed)
rng = rng_for(args.seed, "sanity", "identical")
for r in rng.sample(rows, args.n):
    jobs.append(("identical", r["list_name"], r["list_name"]))

rng = rng_for(args.seed, "sanity", "unrelated")
made = 0
while made < args.n:
    a, b = rng.sample(rows, 2)
    if a["seed_id"] == b["seed_id"] or tokens(a["list_name"]) & tokens(b["list_name"]):
        continue
    jobs.append(("unrelated", a["list_name"], b["list_name"]))
    made += 1

rng = rng_for(args.seed, "sanity", "swap")
for r in rng.sample(rows, 2 * args.n):
    jobs.append(("swap_original", r["query"], r["list_name"]))
    jobs.append(("swap_reversed", r["list_name"], r["query"]))


async def run():
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}"}
    sem = asyncio.Semaphore(16)
    async with httpx.AsyncClient(timeout=60, headers=headers) as client:

        async def one(job):
            async with sem:
                return job, await api_votes(client, args.model, job[1], job[2], args.k)

        return await asyncio.gather(*(one(j) for j in jobs))


results = asyncio.run(run())
with open(args.out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["control", "query", "listed", "yes", "k", "unparseable"])
    for (control, q, listed), r in results:
        w.writerow([control, q, listed, r["yes"], args.k, r["unparseable"]])

cost = cost_usd(
    sum(r["prompt_tokens"] for _, r in results), sum(r["completion_tokens"] for _, r in results)
)
print(f"calls {len(results)}, cost estimate {cost:.4f} USD (list price, unverified)")
for control in ["identical", "unrelated", "swap_original", "swap_reversed"]:
    ys = [r["yes"] for (c, _, _), r in results if c == control]
    all5 = sum(y == args.k for y in ys) / len(ys) * 100
    any_yes = sum(y > 0 for y in ys) / len(ys) * 100
    print(
        f"{control:15s} n={len(ys):4d}  5/5 Yes {all5:5.1f}%   "
        f"at least one Yes {any_yes:5.1f}%   mean yes votes {sum(ys) / len(ys):.2f}"
    )

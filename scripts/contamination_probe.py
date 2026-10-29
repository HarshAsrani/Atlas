"""Contamination probe (Week 4, D-025): is the API judge better on real names than fictional ones?

Run:  add OPENAI_API_KEY to the repo-root .env, then python scripts/contamination_probe.py [--n 300] [--k 5] [--limit N]
Real group: dev entities (primary name only). Fictional group: recombined names from the train
seeds (`build_panel` control kinds). Each name gets the 4 name-only categories and the 12 attacks;
the judge sees (query, the entity's own name); a hit is a majority of k Yes. A control pairs each
query with another entity of its group. Output: data/results/<tag>_contamination_pairs.csv and
_contamination.json. Dev and train seeds only; no test or gold name is sent to the API.
"""

import argparse
import asyncio
import csv
import json
from collections import defaultdict
from pathlib import Path

from atlas.api_judge import cost_usd, vote_all
from atlas.attacks import ATTACKS
from atlas.config import OPENAI_API_KEY
from atlas.pairs import build_panel
from atlas.perturb import CATEGORIES
from atlas.seeds import DEFAULT_XML, load_seeds, name_index, rng_for

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev")
p.add_argument("--n", type=int, default=300, help="entities per group")
p.add_argument("--k", type=int, default=5)
p.add_argument("--model", default="gpt-6-luna")
p.add_argument("--limit", type=int, help="score only the first N pairs (a trial)")
p.add_argument("--boot", type=int, default=1000)
p.add_argument("--seed", type=int, default=0)
p.add_argument("--max-cost", type=float, default=2.0)
p.add_argument("--xml", default=DEFAULT_XML)
p.add_argument("--split-file", default="data/splits/split_v1.csv")
p.add_argument("--out-dir", default="data/results")
args = p.parse_args()
if not OPENAI_API_KEY:
    raise SystemExit("OPENAI_API_KEY is not set; copy .env.example to .env and add your key")

NAME_ONLY = ("exact", "spelling_variant", "typo", "partial")
seeds = load_seeds(args.xml)
with open(args.split_file, newline="") as f:
    split = {r["id"]: r["split"] for r in csv.DictReader(f)}
half = args.n // 2

real = []
for schema in ("Person", "Organization"):
    pool = [s for s in seeds if split[s["id"]] == args.tag and s["schema"] == schema]
    pool.sort(key=lambda s: rng_for(args.seed, s["id"], "contamination").random())
    real += [{**s, "aliases": [], "weak_aliases": [], "native_names": []} for s in pool[:half]]

train = [s for s in seeds if split[s["id"]] == "train"]
panel = build_panel(train, name_index(seeds), args.seed, 1000)
fictional = []
for kind, schema in (("control_person", "Person"), ("control_org", "Organization")):
    for r in [r for r in panel if r["kind"] == kind and not r["collision"]][:half]:
        parts = r["query"].split()
        name_parts = [("First Name", " ".join(parts[:-1])), ("Last Name", parts[-1])]
        fictional.append(
            {
                "id": f"F{len(fictional):04d}",
                "name": r["query"],
                "schema": schema,
                "aliases": [],
                "weak_aliases": [],
                "native_names": [],
                "name_parts": name_parts if schema == "Person" else [("Entity Name", r["query"])],
            }
        )

items = []  # one dict per pair
for group, ents in (("real", real), ("fictional", fictional)):
    for e in ents:
        queries = [(c, CATEGORIES[c](e, rng_for(args.seed, e["id"], c))) for c in NAME_ONLY]
        queries += [
            (a, fn(e["name"], rng_for(args.seed, f"{e['id']}|{a}", "attack")))
            for a, fn in ATTACKS.items()
        ]
        for qtype, out in queries:
            if out:
                items.append(
                    {
                        "group": group,
                        "entity": e["id"],
                        "type": qtype,
                        "query": out[0],
                        "listed": e["name"],
                        "control": 0,
                    }
                )
    for i, e in enumerate(ents):  # control: the same query against another entity of the group
        other = ents[(i + 1) % len(ents)]
        items += [
            {**it, "listed": other["name"], "control": 1} for it in items if it["entity"] == e["id"]
        ]
items = items[: args.limit]
print(f"{len(real)} real, {len(fictional)} fictional entities; {len(items)} pairs, k={args.k}")

cache = Path(
    f"{args.out_dir}/{args.tag}_contamination_votes.jsonl"
)  # one line per pair: resume point
res = [json.loads(line) for line in cache.read_text().splitlines()] if cache.exists() else []
res = res[: len(items)]
for i in range(len(res), len(items), 500):
    pairs = [(it["query"], it["listed"]) for it in items[i : i + 500]]
    got = asyncio.run(vote_all(pairs, args.model, args.k, OPENAI_API_KEY))
    keep = [{x: r[x] for x in ("yes", "prompt_tokens", "completion_tokens")} for r in got]
    res += keep
    with open(cache, "a") as f:
        f.writelines(json.dumps(r) + "\n" for r in keep)
    print(f"{len(res)}/{len(items)} pairs", flush=True)
spent = cost_usd(sum(r["prompt_tokens"] for r in res), sum(r["completion_tokens"] for r in res))
if spent > args.max_cost:
    print(f"warning: estimated cost {spent:.3f} USD passed --max-cost {args.max_cost}")
for it, r in zip(items, res, strict=True):
    it |= {"yes": r["yes"], "k": args.k, "hit": int(r["yes"] * 2 > args.k)}

with open(f"{args.out_dir}/{args.tag}_contamination_pairs.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(items[0]))
    w.writeheader()
    w.writerows(items)


def rate(rows):
    return 100 * sum(r["hit"] for r in rows) / len(rows) if rows else float("nan")


def groups(rows):
    by = defaultdict(list)
    for r in rows:
        by[r["entity"]].append(r)
    return list(by.values())


rng = rng_for(args.seed, "contamination", "boot")


def boot_diff(pos):
    g = {k: groups([r for r in pos if r["group"] == k]) for k in ("real", "fictional")}
    reps = []
    for _ in range(args.boot):
        sample = {k: [r for c in rng.choices(v, k=len(v)) for r in c] for k, v in g.items()}
        reps.append(rate(sample["real"]) - rate(sample["fictional"]))
    reps.sort()
    return reps[int(0.025 * args.boot)], reps[int(0.975 * args.boot) - 1]


pos = [r for r in items if not r["control"]]
lo, hi = boot_diff(pos)
diff = rate([r for r in pos if r["group"] == "real"]) - rate(
    [r for r in pos if r["group"] == "fictional"]
)
by_type = {
    t: {
        g: round(rate([r for r in pos if r["type"] == t and r["group"] == g]), 1)
        for g in ("real", "fictional")
    }
    for t in sorted({r["type"] for r in pos})
}
out = {
    "k": args.k,
    "model": args.model,
    "entities": {"real": len(real), "fictional": len(fictional)},
    "positive_pairs": len(pos),
    "hit_rate": {
        g: round(rate([r for r in pos if r["group"] == g]), 2) for g in ("real", "fictional")
    },
    "control_hit_rate": {
        g: round(rate([r for r in items if r["control"] and r["group"] == g]), 2)
        for g in ("real", "fictional")
    },
    "diff_points": round(diff, 2),
    "ci95": [round(lo, 2), round(hi, 2)],
    "flag": bool(diff > 5 and lo > 0),
    "by_type": by_type,
    "cost_usd_estimate": round(spent, 4),
}
with open(f"{args.out_dir}/{args.tag}_contamination.json", "w") as f:
    json.dump(out, f, indent=2)
print(json.dumps({k: v for k, v in out.items() if k != "by_type"}, indent=1))

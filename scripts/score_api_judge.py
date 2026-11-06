"""Score shortlisted pairs by API vote share; D-029's single test pass is closed and frozen.

Transport and 5xx errors are not retried because the provider may have completed and billed them.
"""

import argparse
import asyncio
import csv
import hashlib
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
p.add_argument("--max-cost", type=float, default=20.0, help="stop at cumulative cost estimate")
p.add_argument("--fresh", action="store_true", help="ignore and overwrite earlier pair answers")
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--out-dir", default="data/results")
args = p.parse_args()

if args.concurrency < 1 or args.max_cost < 0:
    raise SystemExit("--concurrency must be positive and --max-cost cannot be negative")

out = Path(args.out_dir)
name = "gpt6_luna" + ("_norm" if args.normalize else "")
pairs_path = out / f"{args.tag}_judge_{name}_pairs.csv"
cost_path = out / f"{args.tag}_judge_{name}_cost.json"
scores_path = out / f"{args.tag}_scores_{name}.csv"
manifest_path = Path("data/results/test_run_manifest.json")

if args.tag == "test":
    if (
        args.normalize
        or args.fresh
        or args.limit is not None
        or args.model != "gpt-6-luna"
        or args.k != 5
        or out.resolve() != Path("data/results").resolve()
    ):
        raise SystemExit("D-029 permits only the original raw gpt-6-luna k=5 test run and resume")
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        frozen_hash = manifest.get("artifact_sha256", {}).get(
            "data/results/test_scores_gpt6_luna.csv"
        )
        if frozen_hash and scores_path.exists():
            actual_hash = hashlib.sha256(scores_path.read_bytes()).hexdigest()
            message = "the original D-029 API test pass is complete and frozen"
            if actual_hash != frozen_hash:
                message = "the frozen D-029 API test score hash does not match its manifest"
            raise SystemExit(f"{message}; no API test call or score rewrite is allowed")
        raise SystemExit("the D-029 test manifest exists; API test scoring is closed")
    if not pairs_path.is_file() or scores_path.exists():
        raise SystemExit("a test API run may only resume an existing partial raw pair file")

if not OPENAI_API_KEY:
    raise SystemExit("OPENAI_API_KEY is not set; copy .env.example to .env and add your key")

FIELDS = ["id", "rank", "yes", "k", "unparseable", "answers"]


def read_pairs(path: Path) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def append_pairs(path: Path, rows: list[dict]) -> None:
    new = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        if new:
            writer.writeheader()
        writer.writerows(rows)
        stream.flush()


def prior_usage(path: Path) -> dict:
    """Read the last recorded cumulative usage, or the older per-run record."""
    if not path.exists():
        return {"calls": 0, "prompt": 0, "completion": 0, "served": []}
    record = json.loads(path.read_text())
    return {
        "calls": record.get("calls_total", record.get("calls_this_run", 0)),
        "prompt": record.get("prompt_tokens_total", record.get("prompt_tokens_this_run", 0)),
        "completion": record.get(
            "completion_tokens_total", record.get("completion_tokens_this_run", 0)
        ),
        "served": record.get("served_models_cumulative", record.get("served_models", [])),
    }


if args.fresh and pairs_path.exists() and not cost_path.exists():
    raise SystemExit(
        "cannot --fresh: the existing pair file has no cost record for cumulative spend"
    )
if args.fresh:
    pairs_path.unlink(missing_ok=True)
if pairs_path.exists() and not cost_path.exists() and read_pairs(pairs_path):
    raise SystemExit(
        "existing pair answers have no cost record; refusing to resume or reset with unknown spend"
    )
baseline = prior_usage(cost_path)

queries = {}
for file, idc, qc, kind in [
    ("recall", "pair_id", "query", "clean"),
    ("attacked", "attacked_id", "query_attacked", "attacked"),
    ("panel", "name_id", "query", "neg"),
]:
    with (Path(args.pairs_dir) / f"{args.tag}_{file}.csv").open(newline="") as stream:
        queries |= {row[idc]: (kind, row[qc]) for row in csv.DictReader(stream)}
with (out / f"{args.tag}_candidates.csv").open(newline="") as stream:
    cands = list(csv.DictReader(stream))[: args.limit]

shown = normalize if args.normalize else str
done = {
    (row["id"], row["rank"]): row["yes"]
    for row in read_pairs(pairs_path)
    if row["k"] == str(args.k)
}
if args.normalize:
    raw_path = pairs_path.with_name(pairs_path.name.replace("_norm_pairs.csv", "_pairs.csv"))
    raw = {(row["id"], row["rank"]): row for row in read_pairs(raw_path) if row["k"] == str(args.k)}
    reused = []
    for candidate in cands:
        key = candidate["id"], candidate["rank"]
        row = raw.get(key)
        if row and key not in done and shown(queries[key[0]][1]) == queries[key[0]][1]:
            reused.append(row)
    if reused:
        pairs_path.parent.mkdir(parents=True, exist_ok=True)
        append_pairs(pairs_path, reused)
        done.update({(row["id"], row["rank"]): row["yes"] for row in reused})
    print(f"{len(reused)} pairs reused from the raw run (normalize left the query unchanged)")

todo = [candidate for candidate in cands if (candidate["id"], candidate["rank"]) not in done]
print(f"{len(cands)} pairs, {len(done)} done, {len(todo)} to score with {args.model}, k={args.k}")
if args.tag == "test" and todo:
    raise SystemExit("the recorded D-029 test pass cannot make new API calls")

spent = {"calls": 0, "prompt": 0, "completion": 0, "served": set()}
started = datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_cost(pending_rows: list[dict] | None = None) -> float:
    calls = baseline["calls"] + spent["calls"]
    prompt = baseline["prompt"] + spent["prompt"]
    completion = baseline["completion"] + spent["completion"]
    total = cost_usd(prompt, completion)
    saved_rows = read_pairs(pairs_path)
    all_rows = saved_rows + (pending_rows or [])
    record = {
        "model_requested": args.model,
        "served_models": sorted(spent["served"]),
        "served_models_cumulative": sorted(set(baseline["served"]) | spent["served"]),
        "k": args.k,
        "reasoning_effort": "none",
        "started_utc": started,
        "calls_this_run": spent["calls"],
        "prompt_tokens_this_run": spent["prompt"],
        "completion_tokens_this_run": spent["completion"],
        "cost_usd_estimate_this_run": round(cost_usd(spent["prompt"], spent["completion"]), 6),
        "calls_total": calls,
        "prompt_tokens_total": prompt,
        "completion_tokens_total": completion,
        "cost_usd_estimate_total": round(total, 6),
        "budget_note": (
            "cumulative estimate; checked per concurrent cohort and may pass by one cohort"
        ),
        "cost_note": "third-party list price, confirmed by the owner (atlas/api_judge.py)",
        "pairs_in_file": len(all_rows),
        "unparseable_samples_in_file": sum(int(row["unparseable"]) for row in all_rows),
    }
    temp = cost_path.with_name(cost_path.name + ".tmp")
    temp.write_text(json.dumps(record, indent=2) + "\n")
    temp.replace(cost_path)
    return total


async def run(todo: list[dict]) -> None:
    sem = asyncio.Semaphore(args.concurrency)
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}"}
    pairs_path.parent.mkdir(parents=True, exist_ok=True)
    if not pairs_path.exists():
        pairs_path.write_text(",".join(FIELDS) + "\n")
    async with httpx.AsyncClient(timeout=60, headers=headers) as client:

        async def one(candidate):
            async with sem:
                result = await api_votes(
                    client,
                    args.model,
                    shown(queries[candidate["id"]][1]),
                    candidate["candidate"],
                    args.k,
                )
                return candidate, result

        chunk_size = min(64, args.concurrency)
        for start_at in range(0, len(todo), chunk_size):
            if write_cost() >= args.max_cost:
                print(f"stopped before next batch at --max-cost ${args.max_cost:.2f}")
                break
            chunk = todo[start_at : start_at + chunk_size]
            results = await asyncio.gather(
                *(one(candidate) for candidate in chunk), return_exceptions=True
            )
            errors, rows = [], []
            for result in results:
                if isinstance(result, BaseException):
                    errors.append(result)
                    continue
                candidate, vote = result
                rows.append(
                    {
                        "id": candidate["id"],
                        "rank": candidate["rank"],
                        "yes": vote["yes"],
                        "k": args.k,
                        "unparseable": vote["unparseable"],
                        "answers": json.dumps(vote["answers"]),
                    }
                )
                spent["calls"] += 1
                spent["prompt"] += vote["prompt_tokens"]
                spent["completion"] += vote["completion_tokens"]
                spent["served"].add(vote["served_model"])
            # Persist usage first: an interrupted file append can overcount, but cannot hide spend.
            total = write_cost(rows)
            append_pairs(pairs_path, rows)
            print(
                f"{min(start_at + len(chunk), len(todo))}/{len(todo)} pairs; "
                f"cumulative estimate ${total:.4f}",
                flush=True,
            )
            if errors:
                if any(
                    isinstance(error, httpx.TransportError)
                    or (
                        isinstance(error, httpx.HTTPStatusError)
                        and error.response.status_code >= 500
                    )
                    for error in errors
                ):
                    print("an API outcome may be billable; inspect provider usage before resuming")
                raise errors[0]
            if total >= args.max_cost:
                print(f"stopped after batch at cumulative --max-cost ${args.max_cost:.2f}")
                break


if todo:
    asyncio.run(run(todo))
if not pairs_path.exists():
    pairs_path.parent.mkdir(parents=True, exist_ok=True)
    pairs_path.write_text(",".join(FIELDS) + "\n")
write_cost()
done = {
    (row["id"], row["rank"]): row["yes"]
    for row in read_pairs(pairs_path)
    if row["k"] == str(args.k)
}
if len(done) < len(cands):
    raise SystemExit(f"{len(cands) - len(done)} pairs not scored yet; rerun to resume")
best = best_per_query([(i, int(value) / args.k) for (i, _), value in done.items() if i in queries])
with scores_path.open("w", newline="") as stream:
    writer = csv.writer(stream)
    writer.writerow(["id", "kind", "score"])
    writer.writerows((i, queries[i][0], f"{score:.4f}") for i, score in best.items())
print(f"{len(best)} queries -> {scores_path}")

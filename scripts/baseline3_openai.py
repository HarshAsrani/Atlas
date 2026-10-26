"""Baseline 3: run an OpenAI chat model as the judge over a pairs file, record cost and hashes.

Run:  OPENAI_API_KEY=... python scripts/baseline3_openai.py --pairs data/pairs/dev_n200_seed0.jsonl
      --limit 200 --model gpt-6-luna  -> runs/baseline3/<stem>.<model>.{jsonl,summary.json}
Dev pairs only. Results are not tuned on; the test set is not used here.
"""

import argparse
import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timezone

from atlas.judge import SYSTEM, OpenAIJudge, cost_usd
from atlas.pairs import file_sha256

p = argparse.ArgumentParser()
p.add_argument("--pairs", required=True)
p.add_argument("--limit", type=int, default=200)
p.add_argument("--model", default="gpt-6-luna")
p.add_argument("--out-dir", default="runs/baseline3")
args = p.parse_args()

api_key = os.environ.get("OPENAI_API_KEY")
if not api_key:
    raise SystemExit("OPENAI_API_KEY is not set")

with open(args.pairs, encoding="utf-8") as f:
    pairs = [json.loads(line) for line in f][: args.limit]

judge = OpenAIJudge(args.model, api_key)
started = datetime.now(timezone.utc).isoformat(timespec="seconds")
rows = []
for pair in pairs:
    rows.append({**pair, **judge.judge(pair["query"], pair["name"])})

scored = [r for r in rows if r["verdict"] is not None]
conf = Counter((r["label"], r["verdict"]) for r in scored)
prompt_tok = sum(r["prompt_tokens"] for r in rows)
completion_tok = sum(r["completion_tokens"] for r in rows)
stem = os.path.splitext(os.path.basename(args.pairs))[0]
summary = {
    "model_requested": args.model,
    "served_models": sorted({r["served_model"] for r in rows}),
    "reasoning_effort": "none",
    "started_utc": started,
    "pairs_file": args.pairs,
    "pairs_sha256": file_sha256(args.pairs),
    "system_prompt_sha256": hashlib.sha256(SYSTEM.encode()).hexdigest(),
    "n": len(rows),
    "parse_failures": len(rows) - len(scored),
    "tp": conf[(1, True)],
    "fn": conf[(1, False)],
    "fp": conf[(0, True)],
    "tn": conf[(0, False)],
    "prompt_tokens": prompt_tok,
    "completion_tokens": completion_tok,
    "cost_usd_estimate": round(cost_usd(prompt_tok, completion_tok), 6),
    "cost_note": "third-party list price, unverified (see atlas/judge.py)",
}

os.makedirs(args.out_dir, exist_ok=True)
base = os.path.join(args.out_dir, f"{stem}.{args.model}")
with open(f"{base}.jsonl", "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
with open(f"{base}.summary.json", "w") as f:
    json.dump(summary, f, indent=2)
    f.write("\n")
print(json.dumps(summary, indent=2))

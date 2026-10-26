"""Where does the judge's time go? Run on the GPU you score on (see modal_judge.py::profile).

Run:  python scripts/profile_judge.py [--model Qwen/Qwen3.5-2B] [--tag dev]
Scores real shortlist pairs at several batch sizes (16 twice, to expose throttling), splitting
prompt building + tokenizing from the model forward (GPU synchronised), then prints the torch
profiler's top operations for one batch. Scoring only; nothing is written. Read the 'cuda' vs
'cpu' totals: cpu >> cuda means the GPU is waiting for Python/kernel launches, not arithmetic.
"""

import argparse
import csv
import time
from pathlib import Path

import torch

from atlas.judge import load_local, local_scores, prompts, yes_no_ids

p = argparse.ArgumentParser()
p.add_argument("--model", default="Qwen/Qwen3.5-2B")
p.add_argument("--tag", default="dev")
p.add_argument("--n", type=int, default=512, help="pairs to time per batch size")
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--results-dir", default="data/results")
args = p.parse_args()

queries = {}
for file, idc, qc in [
    ("recall", "pair_id", "query"),
    ("attacked", "attacked_id", "query_attacked"),
]:
    with open(Path(args.pairs_dir) / f"{args.tag}_{file}.csv", newline="") as f:
        queries |= {r[idc]: r[qc] for r in csv.DictReader(f)}
with open(Path(args.results_dir) / f"{args.tag}_candidates.csv", newline="") as f:
    cands = [r for r in csv.DictReader(f) if r["id"] in queries][: args.n]
pairs = [(queries[c["id"]], c["candidate"]) for c in cands]

tok, model, device = load_local(args.model)
yes, no = yes_no_ids(tok)
print(f"device {device}, dtype {next(model.parameters()).dtype}, {len(pairs)} pairs")


def sync():
    if device == "cuda":
        torch.cuda.synchronize()


def prepare(batch):
    texts = prompts(tok, batch)
    return tok(texts, return_tensors="pt", padding=True, pad_to_multiple_of=16).to(device)


def forward(enc):
    with torch.no_grad():
        return model(**enc, logits_to_keep=1).logits[:, -1, :]


forward(prepare(pairs[:8]))  # warm-up: kernel compilation and autotuning happen here
sync()
for bs in (16, 64, 128, 16):  # 16 twice: a slower second pass means the GPU is throttling
    t_prep = t_fwd = tokens = 0.0
    for i in range(0, len(pairs) - bs + 1, bs):
        a = time.time()
        enc = prepare(pairs[i : i + bs])
        sync()
        b = time.time()
        forward(enc)
        sync()
        t_prep, t_fwd = t_prep + b - a, t_fwd + time.time() - b
        tokens += enc["input_ids"].numel()
    n = len(pairs) // bs * bs
    print(
        f"batch {bs:4}: {n / (t_prep + t_fwd):6.1f} pairs/s  (prepare {t_prep:5.1f}s, "
        f"forward {t_fwd:5.1f}s, {tokens / n:.0f} tokens/pair incl. padding)"
    )

t = time.time()
local_scores(pairs, tok, model, device, 16)
sync()
rate = len(pairs) / (time.time() - t)
print(f"local_scores (sorted, as used by score_judge), batch 16: {rate:.1f} pairs/s")

enc = prepare(pairs[:64])
acts = [torch.profiler.ProfilerActivity.CPU]
acts += [torch.profiler.ProfilerActivity.CUDA] if device == "cuda" else []
with torch.profiler.profile(activities=acts) as prof:
    forward(enc)
    sync()
sort = "cuda_time_total" if device == "cuda" else "cpu_time_total"
print(prof.key_averages().table(sort_by=sort, row_limit=12, max_name_column_width=60))

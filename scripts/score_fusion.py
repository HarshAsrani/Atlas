"""Arm A3 (D-027): fuse the encoder cosine with token-set similarity, per listed name.

Run:  python scripts/score_fusion.py --encoder models/enc_a2 [--weights 0,0.1,0.25,0.5]
        [--name a3] [--tag dev]       (Mac; needs the `encoder` extra and trained weights)
For every query and every listed name: fused = (1 - w) x cosine + w x token_set, with the
encoder reading normalized, lowercased text (as `enc_a2_norm`) and token_set on the same
normalized strings. The query's score is its best fused score over the whole list. Writes
data/results/<tag>_scores_<name>w<100 w>_norm.csv per weight; w = 0 must reproduce the encoder's
own `_norm` scores (the check printed at the end if that file exists).
"""

import argparse
import csv
import time
from pathlib import Path

import numpy as np
from rapidfuzz import fuzz, process

from atlas.attacks import normalize
from atlas.baselines import listed_strings
from atlas.encoder import encode, load
from atlas.evalio import guard_test_outputs, load_scores, query_items
from atlas.fusion import fused_best
from atlas.seeds import DEFAULT_XML, load_seeds, norm_key

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev")
p.add_argument("--encoder", required=True)
p.add_argument("--weights", default="0,0.1,0.25,0.5")
p.add_argument("--name", default="a3")
p.add_argument("--check-against", help="system whose scores w = 0 must match (default: none)")
p.add_argument(
    "--matches", action="store_true", help="also record the winning listed name per query"
)
p.add_argument("--chunk", type=int, default=256)
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--out-dir", default="data/results")
p.add_argument("--xml", default=DEFAULT_XML)
p.add_argument("--device", choices=["mps", "cuda", "cpu"])
args = p.parse_args()

weights = [float(w) for w in args.weights.split(",")]
score_paths = [
    Path(args.out_dir) / f"{args.tag}_scores_{args.name}w{round(100 * w):02d}_norm.csv"
    for w in weights
]
match_paths = (
    [
        Path(args.out_dir) / f"{args.tag}_matches_{args.name}w{round(100 * w):02d}_norm.csv"
        for w in weights
    ]
    if args.matches
    else []
)
guard_test_outputs(
    args.tag,
    args.out_dir,
    score_paths + match_paths,
)
Path(args.out_dir).mkdir(parents=True, exist_ok=True)
items = query_items(args.pairs_dir, args.tag)
listed = listed_strings(load_seeds(args.xml))
fold = lambda t: normalize(t).casefold()  # noqa: E731
tok, model, device = load(args.encoder, args.device)
list_vecs = encode(tok, model, [fold(t) for t in listed], device)
query_vecs = encode(tok, model, [fold(q) for _, _, q in items], device)
list_nk = [norm_key(normalize(t)) for t in listed]  # what tokenset_norm compares
query_nk = [norm_key(normalize(q)) for _, _, q in items]

best = {w: [] for w in weights}
matches = {w: [] for w in weights} if args.matches else None
start = time.time()
for i in range(0, len(items), args.chunk):
    cos = (query_vecs[i : i + args.chunk] @ list_vecs.T).numpy()
    ts = (
        process.cdist(
            query_nk[i : i + args.chunk],
            list_nk,
            scorer=fuzz.token_set_ratio,
            dtype=np.uint8,
            workers=-1,
        )
        / 100
    )
    for w, v in fused_best(cos, ts, weights).items():
        best[w] += v.tolist()
        if matches is not None:
            matches[w] += ((1 - w) * cos + w * ts).argmax(axis=1).tolist()
    print(
        f"{min(i + args.chunk, len(items))}/{len(items)} queries, {time.time() - start:.0f}s",
        flush=True,
    )

for w, scores in best.items():
    system = f"{args.name}w{round(100 * w):02d}_norm"
    path = Path(args.out_dir) / f"{args.tag}_scores_{system}.csv"
    with open(path, "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["id", "kind", "score"])
        out.writerows((i, k, f"{s:.6f}") for (i, k, _), s in zip(items, scores, strict=True))
    print(f"w = {w}: {path}")
    if matches is not None:
        match_path = Path(args.out_dir) / f"{args.tag}_matches_{system}.csv"
        with match_path.open("w", newline="") as f:
            out = csv.writer(f)
            out.writerow(["id", "kind", "match"])
            out.writerows((i, k, listed[j]) for (i, k, _), j in zip(items, matches[w], strict=True))
        print(f"matches: {match_path}")
if args.check_against and 0.0 in best:
    ref = load_scores(args.out_dir, args.tag, args.check_against)
    diff = max(abs(ref[i] - s) for (i, _, _), s in zip(items, best[0.0], strict=True))
    print(f"check: largest difference between w = 0 and {args.check_against}: {diff:.6f}")

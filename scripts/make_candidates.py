"""Encoder shortlist for the judge baselines: the k best listed strings per query (D-019).

Run:  python scripts/make_candidates.py --encoder models/encoder_v1 [--tag dev] [--k 5]
Needs the `encoder` extra and trained weights (run it where the weights are, e.g. the Mac).
Queries are normalized and lowercased like `encoder_norm` (D-016, D-017); candidates are written
as listed. Output: data/results/<tag>_candidates.csv with id, kind, rank, candidate, cosine.
"""

import argparse
import csv
from pathlib import Path

from atlas.attacks import normalize
from atlas.baselines import listed_strings
from atlas.encoder import encode, load
from atlas.judge import top_candidates
from atlas.seeds import DEFAULT_XML, load_seeds

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev")
p.add_argument("--encoder", required=True)
p.add_argument("--k", type=int, default=5)
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--out-dir", default="data/results")
p.add_argument("--xml", default=DEFAULT_XML)
p.add_argument("--device", choices=["mps", "cuda", "cpu"])
args = p.parse_args()


def rows(name: str) -> list[dict]:
    with open(Path(args.pairs_dir) / f"{args.tag}_{name}.csv", newline="") as f:
        return list(csv.DictReader(f))


items = (
    [(r["pair_id"], "clean", r["query"]) for r in rows("recall")]
    + [(r["attacked_id"], "attacked", r["query_attacked"]) for r in rows("attacked")]
    + [(r["name_id"], "neg", r["query"]) for r in rows("panel")]
)
listed = listed_strings(load_seeds(args.xml))
tok, model, device = load(args.encoder, args.device)
fold = lambda t: normalize(t).casefold()  # noqa: E731
list_vecs = encode(tok, model, [fold(t) for t in listed], device)
query_vecs = encode(tok, model, [fold(q) for _, _, q in items], device)
cands = top_candidates(query_vecs, list_vecs, args.k)

path = Path(args.out_dir) / f"{args.tag}_candidates.csv"
with open(path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "kind", "rank", "candidate", "cosine"])
    for (i, kind, _), cs in zip(items, cands, strict=True):
        w.writerows((i, kind, r, listed[j], f"{c:.6f}") for r, (j, c) in enumerate(cs, 1))
print(f"{len(items)} queries x {args.k} candidates -> {path}")

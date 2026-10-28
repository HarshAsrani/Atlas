"""Score every clean positive, attacked positive and negatives-panel name with each system.

Run:  python scripts/score_systems.py [--tag dev] [--systems jw,jw_norm,tokenset,tokenset_norm]
                                      [--encoder PATH_OR_HF_ID]
Reads data/pairs/<tag>_recall.csv, _attacked.csv, _panel.csv; writes one file per system,
data/results/<tag>_scores_<system>.csv with columns id, kind (clean|attacked|neg), score.
Systems (jw, tokenset, lev, encoder) screen against primary names + strong aliases + native
names (D-015); the encoder lowercases queries and list (D-017); lev is only a second matcher
for the power check. A "_norm" system runs attacks.normalize on the queries and on the
list first (the on/off ablation, D-007).
--encoder adds `encoder` and `encoder_norm` (or NAME and NAME_norm with --encoder-name; needs
the `encoder` extra and trained weights).
Scoring only: no thresholds and no metrics here (see scripts/report_baselines.py).
"""

import argparse
import csv
import time
from pathlib import Path

from atlas.attacks import normalize
from atlas.baselines import (
    jaro_winkler_scores,
    levenshtein_scores,
    screening_list,
    token_set_scores,
)
from atlas.seeds import DEFAULT_XML, load_seeds

STRING = {"jw": jaro_winkler_scores, "tokenset": token_set_scores, "lev": levenshtein_scores}

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev")
p.add_argument("--systems", default="jw,jw_norm,tokenset,tokenset_norm")
p.add_argument(
    "--encoder", help="trained model directory or Hugging Face id (adds encoder, encoder_norm)"
)
p.add_argument("--encoder-name", default="encoder", help="system name for --encoder (D-027 arms)")
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--out-dir", default="data/results")
p.add_argument("--xml", default=DEFAULT_XML)
p.add_argument("--device", choices=["mps", "cuda", "cpu"], help="encoder device (default: best)")
args = p.parse_args()

pairs, out = Path(args.pairs_dir), Path(args.out_dir)
out.mkdir(parents=True, exist_ok=True)


def rows(name: str) -> list[dict]:
    with open(pairs / f"{args.tag}_{name}.csv", newline="") as f:
        return list(csv.DictReader(f))


items = (
    [(r["pair_id"], "clean", r["query"]) for r in rows("recall")]
    + [(r["attacked_id"], "attacked", r["query_attacked"]) for r in rows("attacked")]
    + [(r["name_id"], "neg", r["query"]) for r in rows("panel")]
)
queries = [q for _, _, q in items]
seeds = load_seeds(args.xml)
systems = [s for s in args.systems.split(",") if s]
if args.encoder:
    systems += [args.encoder_name, args.encoder_name + "_norm"]
print(f"{len(items)} queries ({args.tag}); systems: {', '.join(systems)}")

enc = None
for system in systems:
    start = time.time()
    norm = system.endswith("_norm")
    base = system.removesuffix("_norm")
    qs = [normalize(q) for q in queries] if norm else queries
    pre = normalize if norm else None
    if base == args.encoder_name and args.encoder:
        # D-017: the cased encoder missed case-only differences, so fold both sides to lowercase
        qs = [q.casefold() for q in qs]
        pre = (lambda t: normalize(t).casefold()) if norm else str.casefold
        from atlas.baselines import listed_strings
        from atlas.encoder import encoder_scores, load

        enc = enc or load(args.encoder, args.device)
        scores = encoder_scores(qs, listed_strings(seeds, preprocess=pre), *enc)
    else:
        scores = STRING[base](qs, screening_list(seeds, preprocess=pre))
    path = out / f"{args.tag}_scores_{system}.csv"
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "kind", "score"])
        w.writerows((i, k, f"{s:.6f}") for (i, k, _), s in zip(items, scores, strict=True))
    print(f"  {system:14} {time.time() - start:6.1f}s -> {path}")

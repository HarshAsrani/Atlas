"""List the dev negatives to review under D-023 (pooling) and write a blind review sheet.

Run:  python scripts/make_pool_review.py [--tag dev|test] --labelled-key KEY.csv [KEY.csv ...]
      --key-out POOL_KEY.csv [--force]
Pool = every non-collision panel negative at or above the 1%-FPR threshold of any headline system
(default: jw_norm, encoder_norm, qwen35_2b, gpt6_luna, f0w25_norm, f1w25_norm, f2w25_norm).
Threshold = smallest score t with
share(score > t) <= 1% (the report's convention). Negatives already labelled are left out.
Output: data/audit/<tag>_pool_review_blind.csv (query + 5 shortlist candidates, no kind or score)
and a key (panel kind, which systems flagged it).
"""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--tag", choices=["dev", "test"], default="dev")
p.add_argument("--systems", nargs="*")
p.add_argument(
    "--labelled-key", nargs="*", default=[], help="key files (name_id) of labelled negatives"
)
p.add_argument("--key-out", required=True)
p.add_argument("--out")
p.add_argument("--fpr", type=float, default=0.01)
p.add_argument("--force", action="store_true", help="overwrite existing output files")
args = p.parse_args()

systems = args.systems
if systems is None:
    systems = [
        "jw_norm",
        "encoder_norm",
        "qwen35_2b",
        "gpt6_luna",
        "f0w25_norm",
        "f1w25_norm",
        "f2w25_norm",
    ]
out = args.out or f"data/audit/{args.tag}_pool_review_blind.csv"
out_path, key_path = Path(out), Path(args.key_out)
if out_path.resolve() == key_path.resolve():
    p.error("--out and --key-out must name different files")
existing = [path for path in (out_path, key_path) if path.exists()]
if existing and not args.force:
    p.error(f"refusing to overwrite {', '.join(map(str, existing))}; pass --force to replace")

panel = {r["name_id"]: r for r in csv.DictReader(open(f"data/pairs/{args.tag}_panel.csv"))}
neg = {i for i, r in panel.items() if r["collision"] != "True"}
cands = defaultdict(dict)
for r in csv.DictReader(open(f"data/results/{args.tag}_candidates.csv")):
    cands[r["id"]][int(r["rank"])] = r["candidate"]
labelled = {r["name_id"] for k in args.labelled_key for r in csv.DictReader(open(k))}

flagged_by = defaultdict(list)  # name_id -> systems whose pool contains it
for s in systems:
    sc = {
        r["id"]: float(r["score"])
        for r in csv.DictReader(open(f"data/results/{args.tag}_scores_{s}.csv"))
        if r["kind"] == "neg" and r["id"] in neg
    }
    vals = list(sc.values())
    thr = next(t for t in sorted(set(vals)) if sum(v > t for v in vals) / len(vals) <= args.fpr)
    for i, v in sc.items():
        if v >= thr:
            flagged_by[i].append(s)

pool = sorted(flagged_by)
todo = [i for i in pool if i not in labelled]
print(f"pool {len(pool)}; already labelled {len(pool) - len(todo)}; to review {len(todo)}")
with open(out_path, "w", newline="") as f, open(key_path, "w", newline="") as g:
    w, k = csv.writer(f), csv.writer(g)
    w.writerow(
        ["pool_id", "query"]
        + [f"cand{i}" for i in range(1, 6)]
        + ["same_entity (yes/no)", "confidence (high/low)", "note"]
    )
    k.writerow(["pool_id", "name_id", "kind", "flagged_by"])
    for n, nid in enumerate(todo, 1):
        pid = f"P{n:03d}"
        w.writerow(
            [pid, panel[nid]["query"]] + [cands[nid].get(j, "") for j in range(1, 6)] + ["", "", ""]
        )
        k.writerow([pid, nid, panel[nid]["kind"], " ".join(flagged_by[nid])])

"""List the dev negatives to review under D-023 (pooling) and write a blind review sheet.

Run:  python scripts/make_pool_review.py --labelled-key KEY.csv [KEY.csv ...] --key-out POOL_KEY.csv
Pool = every non-collision panel negative at or above the 1%-FPR threshold of any headline system
(default: jw_norm, encoder_norm, qwen35_2b_norm, gpt6_luna). Threshold = smallest score t with
share(score > t) <= 1% (the report's convention). Negatives already labelled are left out.
Output: data/audit/dev_pool_review_blind.csv (query + 5 shortlist candidates, no kind or score) and
a key OUTSIDE the repo (panel kind, which systems flagged it). Dev only.
"""

import argparse
import csv
from collections import defaultdict

p = argparse.ArgumentParser()
p.add_argument(
    "--systems", nargs="*", default=["jw_norm", "encoder_norm", "qwen35_2b_norm", "gpt6_luna"]
)
p.add_argument(
    "--labelled-key", nargs="*", default=[], help="key files (name_id) of labelled negatives"
)
p.add_argument("--key-out", required=True)
p.add_argument("--out", default="data/audit/dev_pool_review_blind.csv")
p.add_argument("--fpr", type=float, default=0.01)
args = p.parse_args()

panel = {r["name_id"]: r for r in csv.DictReader(open("data/pairs/dev_panel.csv"))}
neg = {i for i, r in panel.items() if r["collision"] != "True"}
cands = defaultdict(dict)
for r in csv.DictReader(open("data/results/dev_candidates.csv")):
    cands[r["id"]][int(r["rank"])] = r["candidate"]
labelled = {r["name_id"] for k in args.labelled_key for r in csv.DictReader(open(k))}

flagged_by = defaultdict(list)  # name_id -> systems whose pool contains it
for s in args.systems:
    sc = {
        r["id"]: float(r["score"])
        for r in csv.DictReader(open(f"data/results/dev_scores_{s}.csv"))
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
with open(args.out, "w", newline="") as f, open(args.key_out, "w", newline="") as g:
    w, k = csv.writer(f), csv.writer(g)
    w.writerow(
        ["pool_id", "query"] + [f"cand{i}" for i in range(1, 6)] + ["same_entity (yes/no)", "note"]
    )
    k.writerow(["pool_id", "name_id", "kind", "flagged_by"])
    for n, nid in enumerate(todo, 1):
        pid = f"P{n:03d}"
        w.writerow(
            [pid, panel[nid]["query"]] + [cands[nid].get(j, "") for j in range(1, 6)] + ["", ""]
        )
        k.writerow([pid, nid, panel[nid]["kind"], " ".join(flagged_by[nid])])

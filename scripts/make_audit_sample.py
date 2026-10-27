"""Draw a blinded audit sample of dev panel negatives for the owner to label (D-014 labels check).

Run:  python scripts/make_audit_sample.py --exclude-key OLD_KEY.csv --key-out NEW_KEY.csv [--n 200]
Output: data/audit/dev_audit<N>_blind.csv (query + its 5 shortlist candidates, no kind or score)
        and a key file OUTSIDE the repo (panel kind, judge vote share) for scoring after labelling.
Half the sample comes from queries where the OpenAI judge answered Yes 5 of 5 times, half from all
other non-collision negatives; both halves are stratified by panel kind. Dev only.
"""

import argparse
import csv
from collections import defaultdict

from atlas.seeds import rng_for

p = argparse.ArgumentParser()
p.add_argument("--n", type=int, default=200)
p.add_argument("--seed", type=int, default=0)
p.add_argument(
    "--exclude-key", nargs="*", default=[], help="key files of earlier audits to leave out"
)
p.add_argument("--key-out", required=True)
p.add_argument("--out")
p.add_argument("--prefix", default="B", help="audit id prefix")
args = p.parse_args()

panel = {r["name_id"]: r for r in csv.DictReader(open("data/pairs/dev_panel.csv"))}
score = {
    r["id"]: float(r["score"])
    for r in csv.DictReader(open("data/results/dev_scores_gpt6_luna.csv"))
}
cands = defaultdict(dict)
for r in csv.DictReader(open("data/results/dev_candidates.csv")):
    cands[r["id"]][int(r["rank"])] = r["candidate"]
exclude = {r["name_id"] for k in args.exclude_key for r in csv.DictReader(open(k))}
args.out = args.out or f"data/audit/dev_audit{args.n}_blind.csv"

pool = {"judge_5of5": defaultdict(list), "other": defaultdict(list)}
for nid, r in panel.items():
    if r["collision"] == "True" or nid in exclude or nid not in score:
        continue
    pool["judge_5of5" if score[nid] == 1.0 else "other"][r["kind"]].append(nid)

picked = []  # (name_id, group)
for group, by_kind in pool.items():
    total = sum(len(v) for v in by_kind.values())
    want = args.n // 2
    kinds = sorted(by_kind)
    quota = {k: round(want * len(by_kind[k]) / total) for k in kinds}
    quota[kinds[-1]] += want - sum(quota.values())  # rounding remainder
    for k in kinds:
        rng = rng_for(args.seed, f"{group}|{k}", f"audit{args.n}")
        picked += [
            (n, group) for n in rng.sample(sorted(by_kind[k]), min(quota[k], len(by_kind[k])))
        ]

rng_for(args.seed, "order", f"audit{args.n}").shuffle(picked)
with open(args.out, "w", newline="") as f, open(args.key_out, "w", newline="") as g:
    w = csv.writer(f)
    w.writerow(
        ["audit_id", "query"] + [f"cand{i}" for i in range(1, 6)] + ["same_entity (yes/no)", "note"]
    )
    k = csv.writer(g)
    k.writerow(["audit_id", "name_id", "kind", "group", "judge_vote_share"])
    for i, (nid, group) in enumerate(picked, 1):
        aid = f"{args.prefix}{i:03d}"
        w.writerow(
            [aid, panel[nid]["query"]] + [cands[nid].get(j, "") for j in range(1, 6)] + ["", ""]
        )
        k.writerow([aid, nid, panel[nid]["kind"], group, score[nid]])
print(f"{len(picked)} rows -> {args.out}; key -> {args.key_out}")

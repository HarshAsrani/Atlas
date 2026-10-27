"""How many dev panel negatives are real matches? Stratified estimate from the audit (D-023).

Run:  python scripts/audit_estimate.py [--boot 2000]
Reads the two audit label files and keys in data/audit/, data/pairs/dev_panel.csv
and the gpt6_luna scores. Strata are (judge 5/5 or other) x panel kind; each stratum's yes rate is
scaled to its size among the non-collision negatives. Rows a model drafted and nobody reviewed are
left out. Prints the count, its share, and a 95% bootstrap interval (resampling within strata).
"""

import argparse
from collections import defaultdict

from atlas.evalio import load_scores, read_rows
from atlas.seeds import rng_for

p = argparse.ArgumentParser()
p.add_argument("--boot", type=int, default=2000)
p.add_argument("--seed", type=int, default=0)
args = p.parse_args()

panel = {
    r["name_id"]: r for r in read_rows("data/pairs/dev_panel.csv") if r["collision"] == "False"
}
judge = load_scores("data/results", "dev", "gpt6_luna")
group = lambda nid: "judge_5of5" if judge[nid] == 1.0 else "other"  # noqa: E731
size = defaultdict(int)
for nid, r in panel.items():
    size[group(nid), r["kind"]] += 1

yes = {}  # name_id -> 1 if labelled the same entity
for labels, key, id_col in (
    ("data/audit/dev_audit_labels.csv", "data/audit/dev_audit_key.csv", "audit_id"),
    ("data/audit/dev_audit200_labels.csv", "data/audit/dev_audit200_key.csv", "audit_id"),
):
    names = {r[id_col]: r["name_id"] for r in read_rows(key)}
    for r in read_rows(labels):
        if "NOT reviewed" not in r.get("source", ""):
            yes[names[r["audit_id"]]] = int(r["same_entity"] == "yes")
sample = defaultdict(list)
for nid, v in yes.items():
    sample[group(nid), panel[nid]["kind"]].append(v)


def estimate(sample) -> float:
    return sum(size[s] * sum(v) / len(v) for s, v in sample.items())


point = estimate(sample)
rng = rng_for(args.seed, "audit", "estimate")
reps = sorted(
    estimate({s: rng.choices(v, k=len(v)) for s, v in sample.items()}) for _ in range(args.boot)
)
n = len(panel)
lo, hi = reps[int(0.025 * args.boot)], reps[int(0.975 * args.boot) - 1]
print(f"audited {len(yes)} negatives; {sum(yes.values())} look like the same entity")
print(
    f"estimated real matches among {n} negatives: {point:.0f} ({100 * point / n:.1f}%), "
    f"95% bootstrap {100 * lo / n:.1f}-{100 * hi / n:.1f}%"
)

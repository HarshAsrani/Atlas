"""Metrics for the scored systems on a split: recall at 1% FPR, clean and attacked (Day 19).

Run:  python scripts/report_baselines.py [--tag dev] [--boot 2000]
Reads data/pairs/<tag>_{recall,attacked,panel}.csv and data/results/<tag>_scores_*.csv; prints
markdown tables and writes data/results/<tag>_baselines.json. Collision rows are held out.
--panel-labels FILE [--drop all|high] reports on the corrected panel (D-023) to *_corrected_*.json.
The threshold is set on the CLEAN negatives panel (D-016); the attacked pooled recall pools every
(pair, attack) row (Gate 2). Intervals: cluster bootstrap over entities, `--boot` replicates.
"""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from atlas.attacks import HELD_OUT
from atlas.stats import (
    bootstrap_diff,
    bootstrap_recall,
    ci,
    recall_at_fpr_ties,
    threshold_at_fpr,
)

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev")
p.add_argument("--boot", type=int, default=2000)
p.add_argument("--fpr", type=float, default=0.01)
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--results-dir", default="data/results")
p.add_argument(
    "--panel-labels", help="D-023: CSV of audited negatives; those labelled yes are dropped"
)
p.add_argument("--drop", choices=["all", "high"], default="all", help="which yes labels to drop")
args = p.parse_args()
pairs, res = Path(args.pairs_dir), Path(args.results_dir)


def rows(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


recall = [r for r in rows(pairs / f"{args.tag}_recall.csv") if r["collision"] == "False"]
attacked = [r for r in rows(pairs / f"{args.tag}_attacked.csv") if r["collision"] == "False"]
panel = [r for r in rows(pairs / f"{args.tag}_panel.csv") if r["collision"] == "False"]
if args.panel_labels:  # corrected panel: confirmed near-matches are not negatives (D-023)
    sure = ("high", "owner") if args.drop == "high" else ("high", "owner", "low")
    dropped = {
        r["name_id"]
        for r in rows(Path(args.panel_labels))
        if r["same_entity"] == "yes" and r["confidence"] in sure
    }
    panel = [r for r in panel if r["name_id"] not in dropped]
    print(f"corrected panel (D-023, drop={args.drop}): {len(dropped)} negatives removed\n")
clean_ids, att_ids = [r["seed_id"] for r in recall], [r["seed_id"] for r in attacked]
neg_ids = [
    r["target_id"] or r["name_id"] for r in panel
]  # a hard negative clusters with its target

systems = sorted(f.name.split("_scores_")[1][:-4] for f in res.glob(f"{args.tag}_scores_*.csv"))
order = [
    s
    for s in (
        *("jw", "jw_norm", "tokenset", "tokenset_norm", "encoder", "encoder_norm"),
        *("qwen35_2b", "qwen35_2b_norm"),
        *("gpt6_luna", "gpt6_luna_norm"),
    )
    if s in systems
]
S = {}
for s in order:
    with open(res / f"{args.tag}_scores_{s}.csv", newline="") as f:
        S[s] = {r["id"]: float(r["score"]) for r in csv.DictReader(f)}

pct = lambda x: f"{100 * x:.1f}"  # noqa: E731


def pull(s: str):
    sc = S[s]
    return (
        [sc[r["pair_id"]] for r in recall],
        [sc[r["attacked_id"]] for r in attacked],
        [sc[r["name_id"]] for r in panel],
    )


out = {"tag": args.tag, "fpr": args.fpr, "boot": args.boot, "systems": {}}
print(
    f"## Overall: recall at {args.fpr:.0%} FPR ({len(recall)} clean pairs, {len(attacked)} "
    f"attacked rows, {len(panel)} negatives; collisions held out)\n"
)
print(
    "| system | clean recall (95% CI) | attacked pooled recall (95% CI) | threshold "
    "| negatives tied at it | attacked recall if ties split at random |"
)
print("|---|---|---|---|---|---|")
for s in order:
    clean, att, neg = pull(s)
    thr = threshold_at_fpr(neg, args.fpr)
    tied = sum(x == thr for x in neg)
    cl = ci(bootstrap_recall(clean, clean_ids, neg, neg_ids, args.fpr, args.boot))
    at = ci(bootstrap_recall(att, att_ids, neg, neg_ids, args.fpr, args.boot))
    c_strict, _ = recall_at_fpr_ties(clean, neg, args.fpr)
    a_strict, a_rand = recall_at_fpr_ties(att, neg, args.fpr)
    out["systems"][s] = {
        "threshold": thr, "tied_negatives": tied,
        "clean": {"recall": c_strict, "ci": cl},
        "attacked": {"recall": a_strict, "ci": at, "randomized_ties": a_rand},
    }  # fmt: skip
    print(
        f"| {s} | {pct(c_strict)} ({pct(cl[0])}-{pct(cl[1])}) "
        f"| {pct(a_strict)} ({pct(at[0])}-{pct(at[1])}) | {thr:.4f} | {tied} | {pct(a_rand)} |"
    )

attacks = sorted(
    {r["attack"] for r in attacked}, key=lambda a: [r["attack"] for r in attacked].index(a)
)
print("\n## Attacked recall by attack (strict; held-out attacks marked *)\n")
print("| attack | rows | " + " | ".join(order) + " |\n|---|---|" + "---|" * len(order))
per_attack = defaultdict(dict)
for a in attacks:
    idx = [i for i, r in enumerate(attacked) if r["attack"] == a]
    cells = []
    for s in order:
        _, att, neg = pull(s)
        thr = threshold_at_fpr(neg, args.fpr)
        v = sum(att[i] > thr for i in idx) / len(idx)
        per_attack[s][a] = v
        cells.append(pct(v))
    print(f"| {a}{'*' if a in HELD_OUT else ''} | {len(idx)} | " + " | ".join(cells) + " |")
held = [i for i, r in enumerate(attacked) if r["attack"] in HELD_OUT]
trained = [i for i, r in enumerate(attacked) if r["attack"] not in HELD_OUT]
print(
    "| *held-out attacks, pooled* | "
    + f"{len(held)} | "
    + " | ".join(
        pct(sum(pull(s)[1][i] > threshold_at_fpr(pull(s)[2], args.fpr) for i in held) / len(held))
        for s in order
    )
    + " |"
)
print(
    "| *other attacks, pooled* | "
    + f"{len(trained)} | "
    + " | ".join(
        pct(
            sum(pull(s)[1][i] > threshold_at_fpr(pull(s)[2], args.fpr) for i in trained)
            / len(trained)
        )
        for s in order
    )
    + " |"
)
out["per_attack"] = per_attack

cats = sorted(
    {r["category"] for r in recall}, key=lambda c: [r["category"] for r in recall].index(c)
)
print("\n## Clean recall by category (strict)\n")
print("| category | pairs | " + " | ".join(order) + " |\n|---|---|" + "---|" * len(order))
per_cat = defaultdict(dict)
for c in cats:
    idx = [i for i, r in enumerate(recall) if r["category"] == c]
    cells = []
    for s in order:
        clean, _, neg = pull(s)
        v = sum(clean[i] > threshold_at_fpr(neg, args.fpr) for i in idx) / len(idx)
        per_cat[s][c] = v
        cells.append(pct(v))
    print(f"| {c} | {len(idx)} | " + " | ".join(cells) + " |")
out["per_category"] = per_cat

print(
    "\n## Normalization ablation: attacked pooled recall, normalize on minus off (paired, 95% CI)\n"
)
print("| system | off | on | difference (CI) |\n|---|---|---|---|")
for base in ("jw", "tokenset", "encoder", "qwen35_2b", "gpt6_luna"):
    if base in S and f"{base}_norm" in S:
        (_, a0, n0), (_, a1, n1) = pull(base), pull(f"{base}_norm")
        d = bootstrap_diff(a1, a0, att_ids, n1, n0, neg_ids, args.fpr, args.boot)
        lo, hi = ci(d)
        r0 = out["systems"][base]["attacked"]["recall"]
        r1 = out["systems"][f"{base}_norm"]["attacked"]["recall"]
        out.setdefault("normalize_ablation", {})[base] = {"off": r0, "on": r1, "diff_ci": [lo, hi]}
        print(
            f"| {base} | {pct(r0)} | {pct(r1)} | {100 * (r1 - r0):+.1f} "
            f"({100 * lo:+.1f} to {100 * hi:+.1f}) |"
        )

suffix = f"_corrected_{args.drop}" if args.panel_labels else ""
(res / f"{args.tag}_baselines{suffix}.json").write_text(
    json.dumps(out, indent=2, sort_keys=True) + "\n"
)

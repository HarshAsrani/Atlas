"""Encoder hardening arms against the baseline, with the D-027 selection rule.

Run:  python scripts/compare_arms.py --baseline encoder_norm --arms enc_a1_norm,enc_a2_norm
        --panel-labels data/audit/dev_panel_labels.csv [--tag dev] [--boot 2000]
Reads data/pairs/<tag>_{recall,attacked,panel}.csv and the score files of each system. Gate panel
(D-023 item 7: high-confidence labels removed), attacked positives pooled, recall at the fixed FPR,
paired cluster bootstrap over entities. An arm is selectable if its gain over the baseline has a
CI lower bound above 0 and clean recall falls by no more than --max-clean-drop points. Held-out
attacks are listed apart and play no part in the selection.
Writes data/results/<tag>_hardening_compare.json.
"""

import argparse
import json
from pathlib import Path

from atlas.attacks import HELD_OUT
from atlas.evalio import dropped_negatives, load_scores, read_rows
from atlas.stats import bootstrap_diff, ci, recall_at_fpr, recall_at_fpr_ties

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev")
p.add_argument("--baseline", default="encoder_norm")
p.add_argument("--arms", required=True)
p.add_argument("--panel-labels", required=True)
p.add_argument("--boot", type=int, default=2000)
p.add_argument("--fpr", type=float, default=0.01)
p.add_argument("--max-clean-drop", type=float, default=2.0, help="points")
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--results-dir", default="data/results")
p.add_argument("--out-name", default="hardening_compare", help="file stem under results-dir")
args = p.parse_args()

keep = lambda r: r["collision"] == "False"  # noqa: E731
pairs = Path(args.pairs_dir)
clean = [r for r in read_rows(pairs / f"{args.tag}_recall.csv") if keep(r)]
attacked = [r for r in read_rows(pairs / f"{args.tag}_attacked.csv") if keep(r)]
drop = dropped_negatives(args.panel_labels, "high")
panel = [
    r for r in read_rows(pairs / f"{args.tag}_panel.csv") if keep(r) and r["name_id"] not in drop
]
neg_ids = [r["target_id"] or r["name_id"] for r in panel]
pos_ids = [r["seed_id"] for r in attacked]
attacks = sorted({r["attack"] for r in attacked})
S = {s: load_scores(args.results_dir, args.tag, s) for s in [args.baseline, *args.arms.split(",")]}


def parts(s):
    sc = S[s]
    return [sc[r["attacked_id"]] for r in attacked], [sc[r["name_id"]] for r in panel]


def clean_recall(s):
    sc = S[s]
    return recall_at_fpr(
        [sc[r["pair_id"]] for r in clean], [sc[r["name_id"]] for r in panel], args.fpr
    )


def per_attack(s):
    pos, neg = parts(s)
    out = {}
    for a in attacks:
        rows = [(x, r) for x, r in zip(pos, attacked, strict=True) if r["attack"] == a]
        out[a] = recall_at_fpr([x for x, _ in rows], neg, args.fpr)
    return out


base_pos, base_neg = parts(args.baseline)
base_recall = recall_at_fpr_ties(base_pos, base_neg, args.fpr)[0]
base_clean, base_att = clean_recall(args.baseline), per_attack(args.baseline)
print(f"gate panel: {len(panel)} negatives, {len(attacked)} attacked positives, {args.fpr:.0%} FPR")
print(f"baseline {args.baseline}: attacked {100 * base_recall:.1f}, clean {100 * base_clean:.1f}\n")
print("| arm | attacked | gain vs baseline (paired CI) | clean change | selectable |")
print("|---|---|---|---|---|")
out = {"baseline": args.baseline, "fpr": args.fpr, "boot": args.boot, "arms": {}}
for arm in args.arms.split(","):
    pos, neg = parts(arm)
    rec = recall_at_fpr_ties(pos, neg, args.fpr)[0]
    d = bootstrap_diff(pos, base_pos, pos_ids, neg, base_neg, neg_ids, args.fpr, args.boot)
    lo, hi = ci(d)
    dclean = 100 * (clean_recall(arm) - base_clean)
    ok = lo > 0 and dclean >= -args.max_clean_drop
    pa = per_attack(arm)
    out["arms"][arm] = {
        "attacked": rec, "gain": rec - base_recall, "ci": [lo, hi], "clean_change_points": dclean,
        "selectable": ok, "per_attack": pa,
        "held_out": {a: pa[a] - base_att[a] for a in attacks if a in HELD_OUT},
    }  # fmt: skip
    print(
        f"| {arm} | {100 * rec:.1f} | {100 * (rec - base_recall):+.1f} ({100 * lo:+.1f} to "
        f"{100 * hi:+.1f}) | {dclean:+.1f} | {'yes' if ok else 'no'} |"
    )
print("\nper-attack recall change vs baseline (points; * = held out of training)")
print("| attack | " + " | ".join(out["arms"]) + " |\n|---|" + "---|" * len(out["arms"]))
for a in attacks:
    cells = [f"{100 * (v['per_attack'][a] - base_att[a]):+.1f}" for v in out["arms"].values()]
    print(f"| {a}{'*' if a in HELD_OUT else ''} | " + " | ".join(cells) + " |")
ok = [a for a, v in out["arms"].items() if v["selectable"]]
best = max(ok, key=lambda a: out["arms"][a]["attacked"], default=None)
out["selected"] = best
print(f"\nselected: {best or 'none (keep the baseline; hardening did not help)'}")
Path(args.results_dir, f"{args.tag}_{args.out_name}.json").write_text(
    json.dumps(out, indent=2, sort_keys=True) + "\n"
)

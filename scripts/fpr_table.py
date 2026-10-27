"""Attacked recall at several FPR targets for the scored systems (D-024 caveat; Day 21).

Run:  python scripts/fpr_table.py --panel-labels data/audit/dev_panel_labels.csv [--drop high|all]
Operating points use `>=`: the lowest score threshold whose FPR is at most the target, so the
actual FPR is shown beside the target. A coarse score (gpt6_luna has six levels) may have no
threshold under a low target; the cell then shows '-'. `report_baselines.py` uses a strict `>`
(ties unflagged), so its 1% figures differ.
Collision rows are held out. Prints a markdown table; reads no test data.
"""

import argparse
from pathlib import Path

from atlas.evalio import dropped_negatives, load_scores, read_rows

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev")
p.add_argument("--systems", default="jw_norm,encoder_norm,qwen35_2b,gpt6_luna")
p.add_argument("--fprs", default="0.01,0.02,0.05,0.10,0.15,0.20")
p.add_argument("--panel-labels")
p.add_argument("--drop", choices=["all", "high"], default="high")
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--results-dir", default="data/results")
args = p.parse_args()

pairs = Path(args.pairs_dir)
keep = lambda r: r["collision"] == "False"  # noqa: E731
attacked = [r for r in read_rows(pairs / f"{args.tag}_attacked.csv") if keep(r)]
drop = dropped_negatives(args.panel_labels, args.drop) if args.panel_labels else set()
panel = [
    r for r in read_rows(pairs / f"{args.tag}_panel.csv") if keep(r) and r["name_id"] not in drop
]
print(f"{len(attacked)} attacked positives, {len(panel)} negatives ({len(drop)} removed)\n")

fprs = [float(x) for x in args.fprs.split(",")]
print("| system | " + " | ".join(f"{f:.0%}" for f in fprs) + " |")
print("|---|" + "---|" * len(fprs))
for s in args.systems.split(","):
    sc = load_scores(args.results_dir, args.tag, s)
    pos = [sc[r["attacked_id"]] for r in attacked]
    neg = sorted(sc[r["name_id"]] for r in panel)
    cells = []
    for f in fprs:
        # lowest threshold t (a score some negative has, or above all) with share(neg >= t) <= f
        t = next((t for t in sorted(set(neg)) if sum(x >= t for x in neg) <= f * len(neg)), None)
        if t is None:
            cells.append("- (none reachable)")
            continue
        fpr = sum(x >= t for x in neg) / len(neg)
        cells.append(f"{100 * sum(x >= t for x in pos) / len(pos):.1f} (FPR {100 * fpr:.1f})")
    print(f"| {s} | " + " | ".join(cells) + " |")

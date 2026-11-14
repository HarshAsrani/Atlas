"""Summarize existing dev scores for the two weakest held-out attacks; does not score a model."""

import argparse
import json
from pathlib import Path

from atlas.evalio import dropped_negatives, load_scores, read_rows
from atlas.stats import bootstrap_recall, ci, recall_at_fpr_ties

TAG = "dev"
SYSTEM = "f0w25_norm"
ATTACKS = ("phonetic", "flooding")
BOOT = 2000
FPR = 0.01
PAIRS = Path("data/pairs")
RESULTS = Path("data/results")
LABELS = Path("data/audit/dev_panel_labels.csv")
p = argparse.ArgumentParser()
p.add_argument("--system", default=SYSTEM)
p.add_argument("--out", default="data/results/dev_fragility_smoke.json")
p.add_argument("--tag", default=TAG)
p.add_argument("--results-dir", default=str(RESULTS))
p.add_argument("--pairs-dir", default=str(PAIRS))
p.add_argument("--panel-labels", default=str(LABELS))
p.add_argument("--boot", type=int, default=BOOT)
p.add_argument("--force", action="store_true", help="replace the derived analysis JSON")
args = p.parse_args()

tag, system = args.tag, args.system
pairs_dir, results_dir = Path(args.pairs_dir), Path(args.results_dir)
labels, out_path = Path(args.panel_labels), Path(args.out)
OUT = out_path
if OUT.exists() and not args.force:
    raise FileExistsError(f"Refusing to overwrite {OUT}")

attacked = [
    r
    for r in read_rows(pairs_dir / f"{tag}_attacked.csv")
    if r["collision"] == "False" and r["attack"] in ATTACKS
]
panel_rows = [r for r in read_rows(pairs_dir / f"{tag}_panel.csv") if r["collision"] == "False"]
scores = load_scores(results_dir, tag, system)
drop_panels = {
    "original": set(),
    "corrected_high": dropped_negatives(labels, "high"),
    "corrected_all": dropped_negatives(labels, "all"),
}
out = {
    "tag": tag,
    "system": system,
    "attacks": list(ATTACKS),
    "source": "existing dev scores; no inference or test-set access",
    "fpr": FPR,
    "bootstrap_replicates": args.boot,
    "panels": {},
}

for panel_name, drop in drop_panels.items():
    panel = [r for r in panel_rows if r["name_id"] not in drop]
    neg = [scores[r["name_id"]] for r in panel]
    neg_ids = [r["target_id"] or r["name_id"] for r in panel]
    out["panels"][panel_name] = {"negative_count": len(panel), "attacks": {}}
    for attack in ATTACKS:
        rows = [r for r in attacked if r["attack"] == attack]
        if len(rows) < 100:
            raise ValueError(f"{attack} has only {len(rows)} dev rows; expected at least 100")
        pos = [scores[r["attacked_id"]] for r in rows]
        ids = [r["seed_id"] for r in rows]
        point, randomized = recall_at_fpr_ties(pos, neg, FPR)
        interval = ci(bootstrap_recall(pos, ids, neg, neg_ids, FPR, args.boot))
        out["panels"][panel_name]["attacks"][attack] = {
            "rows": len(rows),
            "recall": point,
            "randomized_tie_recall": randomized,
            "ci_95": interval,
        }
        print(
            f"{panel_name:14} {attack:8} n={len(rows):4} "
            f"recall={point:.3f} CI=({interval[0]:.3f}, {interval[1]:.3f})"
        )

out_path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
print(f"wrote {out_path}")

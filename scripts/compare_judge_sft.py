"""Exploratory paired dev comparison for the single judge-SFT run (never reads test files)."""

import argparse
import json
from pathlib import Path

from atlas.attacks import HELD_OUT
from atlas.evalio import dropped_negatives, load_scores, read_rows
from atlas.stats import bootstrap_diff, ci, recall_at_fpr_ties, threshold_at_fpr

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev")
p.add_argument("--baseline", default="qwen35_2b")
p.add_argument("--sft", default="qwen35_2b_sft")
p.add_argument("--encoder", default="f0w25_norm")
p.add_argument("--panel-labels", default="data/audit/dev_panel_labels.csv")
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--results-dir", default="data/results")
p.add_argument("--boot", type=int, default=2000)
p.add_argument("--fpr", type=float, default=0.01)
args = p.parse_args()

keep = lambda row: row["collision"] == "False"  # noqa: E731
pairs, results = Path(args.pairs_dir), Path(args.results_dir)
clean = [r for r in read_rows(pairs / f"{args.tag}_recall.csv") if keep(r)]
attacked = [r for r in read_rows(pairs / f"{args.tag}_attacked.csv") if keep(r)]
all_negatives = [r for r in read_rows(pairs / f"{args.tag}_panel.csv") if keep(r)]
scores = {
    name: load_scores(results, args.tag, name) for name in (args.baseline, args.sft, args.encoder)
}

panels = {
    "original": set(),
    "corrected_high": dropped_negatives(args.panel_labels, "high"),
    "corrected_all": dropped_negatives(args.panel_labels, "all"),
}
out = {
    "tag": args.tag,
    "fpr": args.fpr,
    "bootstrap_replicates": args.boot,
    "metrics": "recall at fixed FPR; collisions excluded; paired entity-cluster bootstrap",
    "panels": {},
}

for panel_name, dropped in panels.items():
    negatives = [r for r in all_negatives if r["name_id"] not in dropped]
    neg_ids = [r["target_id"] or r["name_id"] for r in negatives]
    pos_ids = [r["seed_id"] for r in attacked]
    panel_out = {"negative_count": len(negatives), "systems": {}, "comparisons": {}}
    for system, values in scores.items():
        neg = [values[r["name_id"]] for r in negatives]
        clean_scores = [values[r["pair_id"]] for r in clean]
        attacked_scores = [values[r["attacked_id"]] for r in attacked]
        clean_recall, clean_randomized = recall_at_fpr_ties(clean_scores, neg, args.fpr)
        attacked_recall, attacked_randomized = recall_at_fpr_ties(attacked_scores, neg, args.fpr)
        panel_out["systems"][system] = {
            "clean_recall": clean_recall,
            "clean_recall_randomized_ties": clean_randomized,
            "attacked_recall": attacked_recall,
            "attacked_recall_randomized_ties": attacked_randomized,
        }

    thresholds = {
        system: threshold_at_fpr([scores[system][r["name_id"]] for r in negatives], args.fpr)
        for system in scores
    }
    panel_out["per_attack"] = {}
    for attack in dict.fromkeys(r["attack"] for r in attacked):
        rows = [r for r in attacked if r["attack"] == attack]
        panel_out["per_attack"][attack] = {
            "rows": len(rows),
            "held_out_of_training": attack in HELD_OUT,
            "recall": {
                system: sum(scores[system][r["attacked_id"]] > thresholds[system] for r in rows)
                / len(rows)
                for system in (args.baseline, args.sft, args.encoder)
            },
        }

    for comparator in (args.baseline, args.encoder):
        result = bootstrap_diff(
            [scores[args.sft][r["attacked_id"]] for r in attacked],
            [scores[comparator][r["attacked_id"]] for r in attacked],
            pos_ids,
            [scores[args.sft][r["name_id"]] for r in negatives],
            [scores[comparator][r["name_id"]] for r in negatives],
            neg_ids,
            args.fpr,
            args.boot,
        )
        panel_out["comparisons"][f"{args.sft}_minus_{comparator}"] = {
            "difference": panel_out["systems"][args.sft]["attacked_recall"]
            - panel_out["systems"][comparator]["attacked_recall"],
            "ci_95": ci(result),
        }
    out["panels"][panel_name] = panel_out

    comparison = panel_out["comparisons"][f"{args.sft}_minus_{args.baseline}"]
    print(
        f"{panel_name}: n_neg={len(negatives)} "
        f"zero-shot={panel_out['systems'][args.baseline]['attacked_recall']:.4f} "
        f"SFT={panel_out['systems'][args.sft]['attacked_recall']:.4f} "
        f"SFT-zero-shot={comparison['difference']:+.4f} "
        f"CI={comparison['ci_95']}"
    )

path = results / f"{args.tag}_judge_sft_compare.json"
path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
print(f"wrote {path}")

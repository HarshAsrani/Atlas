"""Compare Qwen SFT seeds and shortlist sizes on the existing dev candidate pairs."""

import argparse
import csv
import json
from pathlib import Path

from atlas.attacks import HELD_OUT
from atlas.evalio import dropped_negatives, read_rows
from atlas.stats import bootstrap_diff, ci, recall_at_fpr_ties, threshold_at_fpr

p = argparse.ArgumentParser()
p.add_argument("--baseline-pairs", default="data/results/dev_judge_qwen35_2b_pairs.csv")
p.add_argument(
    "--sft",
    action="append",
    default=[],
    metavar="NAME=PATH",
    help="SFT pair-score CSV; repeat for each seed",
)
p.add_argument("--panel-labels", default="data/audit/dev_panel_labels.csv")
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--k", default="1,3,5", help="top-candidate cutoffs; each must be <= 5")
p.add_argument("--boot", type=int, default=2000)
p.add_argument("--fpr", type=float, default=0.01)
p.add_argument("--out", default="data/results/dev_qwen_sft_seeds.json")
p.add_argument("--force", action="store_true", help="replace the derived analysis JSON")
args = p.parse_args()


def read_pair_scores(path: Path) -> dict[str, dict[int, float]]:
    with path.open(newline="", encoding="utf-8") as f:
        rows = csv.DictReader(f)
        if rows.fieldnames != ["id", "rank", "score"]:
            raise ValueError(f"Unexpected pair-score columns in {path}: {rows.fieldnames}")
        out: dict[str, dict[int, float]] = {}
        for row in rows:
            qid, rank = row["id"], int(row["rank"])
            if rank in out.setdefault(qid, {}):
                raise ValueError(f"Duplicate query/rank score in {path}: {qid}/{rank}")
            out[qid][rank] = float(row["score"])
    return out


def at_k(values: dict[str, dict[int, float]], k: int) -> dict[str, float]:
    out = {}
    for qid, ranked in values.items():
        selected = [score for rank, score in ranked.items() if rank <= k]
        if not selected:
            raise ValueError(f"No candidate scores at k={k} for {qid}")
        out[qid] = max(selected)
    return out


sft_paths = {}
for item in args.sft or ["sft_seed0=data/results/dev_judge_qwen35_2b_sft_pairs.csv"]:
    name, sep, path = item.partition("=")
    if not sep or not name or not path or name in sft_paths:
        raise ValueError(f"Expected unique NAME=PATH for --sft, got {item!r}")
    sft_paths[name] = Path(path)

cutoffs = sorted({int(v) for v in args.k.split(",")})
if not cutoffs or cutoffs[0] < 1 or cutoffs[-1] > 5:
    raise ValueError("--k values must be integers from 1 to 5")

baseline_pairs = read_pair_scores(Path(args.baseline_pairs))
sft_pairs = {name: read_pair_scores(path) for name, path in sft_paths.items()}
all_scores = {"qwen35_2b": baseline_pairs, **sft_pairs}
query_ids = set(baseline_pairs)
expected_ranks = set(range(1, 6))
if any(set(ranks) != expected_ranks for ranks in baseline_pairs.values()):
    raise ValueError("The zero-shot baseline must have exactly ranks 1 through 5 for each query")
for name, values in sft_pairs.items():
    if set(values) != query_ids:
        raise ValueError(f"{name} query IDs do not match the zero-shot baseline")
    for qid in query_ids:
        if set(values[qid]) != set(baseline_pairs[qid]):
            raise ValueError(
                f"{name} candidate ranks do not match the zero-shot baseline for {qid}"
            )

keep = lambda row: row["collision"] == "False"  # noqa: E731
pairs_dir = Path(args.pairs_dir)
clean = [r for r in read_rows(pairs_dir / "dev_recall.csv") if keep(r)]
attacked = [r for r in read_rows(pairs_dir / "dev_attacked.csv") if keep(r)]
all_negatives = [r for r in read_rows(pairs_dir / "dev_panel.csv") if keep(r)]
panels = {
    "original": set(),
    "corrected_high": dropped_negatives(args.panel_labels, "high"),
    "corrected_all": dropped_negatives(args.panel_labels, "all"),
}
out = {
    "tag": "dev",
    "candidate_source": "frozen encoder_v1 top-5 shortlist",
    "metrics": "recall at fixed FPR; collisions excluded; paired entity-cluster bootstrap",
    "fpr": args.fpr,
    "bootstrap_replicates": args.boot,
    "shortlist_cutoffs": cutoffs,
    "systems": ["qwen35_2b", *sft_paths],
    "panels": {},
}

pos_ids = [r["seed_id"] for r in attacked]
for panel_name, dropped in panels.items():
    negatives = [r for r in all_negatives if r["name_id"] not in dropped]
    neg_ids = [r["target_id"] or r["name_id"] for r in negatives]
    panel_out = {"negative_count": len(negatives), "cutoffs": {}}
    for k in cutoffs:
        scores = {name: at_k(values, k) for name, values in all_scores.items()}
        neg = {name: [values[r["name_id"]] for r in negatives] for name, values in scores.items()}
        clean_scores = {
            name: [values[r["pair_id"]] for r in clean] for name, values in scores.items()
        }
        attacked_scores = {
            name: [values[r["attacked_id"]] for r in attacked] for name, values in scores.items()
        }
        systems = {}
        thresholds = {}
        for name in scores:
            threshold = threshold_at_fpr(neg[name], args.fpr)
            thresholds[name] = threshold
            clean_recall = recall_at_fpr_ties(clean_scores[name], neg[name], args.fpr)
            attacked_recall = recall_at_fpr_ties(attacked_scores[name], neg[name], args.fpr)
            systems[name] = {
                "threshold": threshold,
                "clean_recall": clean_recall[0],
                "clean_randomized_tie_recall": clean_recall[1],
                "attacked_recall": attacked_recall[0],
                "attacked_randomized_tie_recall": attacked_recall[1],
            }

        comparisons = {}
        for name in sft_paths:
            diff = bootstrap_diff(
                attacked_scores[name],
                attacked_scores["qwen35_2b"],
                pos_ids,
                neg[name],
                neg["qwen35_2b"],
                neg_ids,
                args.fpr,
                args.boot,
            )
            comparisons[name + "_minus_qwen35_2b"] = {
                "difference": (
                    systems[name]["attacked_recall"] - systems["qwen35_2b"]["attacked_recall"]
                ),
                "ci_95": ci(diff),
            }

        attacks = {}
        for attack in dict.fromkeys(r["attack"] for r in attacked):
            rows = [r for r in attacked if r["attack"] == attack]
            attacks[attack] = {
                "rows": len(rows),
                "held_out_of_training": attack in HELD_OUT,
                "recall": {
                    name: sum(scores[name][r["attacked_id"]] > thresholds[name] for r in rows)
                    / len(rows)
                    for name in scores
                },
            }

        panel_out["cutoffs"][str(k)] = {
            "systems": systems,
            "comparisons": comparisons,
            "per_attack": attacks,
        }
        print(
            f"{panel_name} k={k}: "
            + " ".join(
                f"{name}={100 * rec['attacked_recall']:.1f}%" for name, rec in systems.items()
            )
        )
    out["panels"][panel_name] = panel_out

output = Path(args.out)
output.parent.mkdir(parents=True, exist_ok=True)
if output.exists() and not args.force:
    raise FileExistsError(f"Refusing to overwrite {output}")
output.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
print(f"wrote {output}")

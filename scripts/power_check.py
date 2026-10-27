"""Day 14 power check for the Gate 2 primary comparison (D-008).

Run:  python scripts/power_check.py [--tag dev_proto] [--n-pos 700] [--n-neg 3000]
Scores the dev prototype with two different matchers (Jaro-Winkler, normalized Levenshtein), takes
how often they disagree on positives at 1% FPR as the paired-disagreement estimate, then finds the
smallest gain in recall (whole points) detected with 80% power at the PLANNED size, using the
prototype's scores as the pilot. Also reruns at half and double the disagreement.
Screens against primary names + aliases (D-015); --primary-only reruns the old D-014 list.
Writes data/pairs/<tag>_power.json. Collision rows are held out, as in the headline.

Day 19 mode:  python scripts/power_check.py --tag dev --systems A,B
Uses the scored files in data/results (scripts/score_systems.py) instead: the pilot is system A's
scores on the ATTACKED dev positives (what Gate 2 pools) and on the clean negatives panel, and the
disagreement is measured between A and B (the better baseline and the second system, e.g. the
encoder). Each of the 700 simulated units draws one random attacked row, which keeps the full
within-pair noise: conservative, it can overstate the smallest detectable gain, not understate it.
Writes data/pairs/<tag>_power_<A>_<B>.json.
--panel-labels FILE [--drop high|all]: corrected panel (D-023); suffix _corrected_<drop>.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from atlas.baselines import jaro_winkler_scores, levenshtein_scores, screening_list
from atlas.power import minimum_detectable_effect
from atlas.seeds import DEFAULT_XML, load_seeds
from atlas.stats import recall_at_fpr, threshold_at_fpr

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev_proto")
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--xml", default=DEFAULT_XML)
p.add_argument("--n-pos", type=int, default=700)
p.add_argument("--n-neg", type=int, default=3000)
p.add_argument("--fpr", type=float, default=0.01)
p.add_argument("--sims", type=int, default=100)
p.add_argument("--boot", type=int, default=200)
p.add_argument(
    "--primary-only", action="store_true", help="old D-014 list (ablation, not the gate)"
)
p.add_argument("--systems", help="A,B: Day 19 mode, read scored files from --results-dir")
p.add_argument("--results-dir", default="data/results")
p.add_argument(
    "--panel-labels", help="D-023: CSV of audited negatives; those labelled yes are dropped"
)
p.add_argument("--drop", choices=["all", "high"], default="high", help="which yes labels to drop")
args = p.parse_args()

d = Path(args.pairs_dir)


def rows(name: str) -> list[dict]:
    with open(d / f"{args.tag}_{name}.csv", newline="") as f:
        return [r for r in csv.DictReader(f) if r["collision"] == "False"]


recall, panel = rows("recall"), rows("panel")
if args.panel_labels:  # corrected panel (D-023); the gate input drops the high-confidence labels
    sure = ("high", "owner") if args.drop == "high" else ("high", "owner", "low")
    with open(args.panel_labels, newline="") as f:
        dropped = {
            r["name_id"]
            for r in csv.DictReader(f)
            if r["same_entity"] == "yes" and r["confidence"] in sure
        }
    panel = [r for r in panel if r["name_id"] not in dropped]
if args.systems:
    sys_a, sys_b = args.systems.split(",")
    attacked = rows("attacked")

    def scored(system: str, ids: list[str]) -> list[float]:
        with open(Path(args.results_dir) / f"{args.tag}_scores_{system}.csv", newline="") as f:
            sc = {r["id"]: float(r["score"]) for r in csv.DictReader(f)}
        return [sc[i] for i in ids]

    pos_ids, neg_ids = [r["attacked_id"] for r in attacked], [r["name_id"] for r in panel]
    a_pos, a_neg = scored(sys_a, pos_ids), scored(sys_a, neg_ids)
    b_pos, b_neg = scored(sys_b, pos_ids), scored(sys_b, neg_ids)
    label_a, label_b, what = sys_a, sys_b, f"{len(attacked)} attacked rows"
else:
    names = screening_list(load_seeds(args.xml), include_aliases=not args.primary_only)
    pq, nq = [r["query"] for r in recall], [r["query"] for r in panel]
    a_pos, a_neg = jaro_winkler_scores(pq, names), jaro_winkler_scores(nq, names)
    b_pos, b_neg = levenshtein_scores(pq, names), levenshtein_scores(nq, names)
    label_a, label_b, what = "Jaro-Winkler", "Levenshtein", f"{len(recall)} pairs"

flag_a = [x > threshold_at_fpr(a_neg, args.fpr) for x in a_pos]
flag_b = [x > threshold_at_fpr(b_neg, args.fpr) for x in b_pos]
disagree = sum(x != y for x, y in zip(flag_a, flag_b, strict=True)) / len(flag_a)
print(f"pilot: {what}, {len(panel)} names (collisions held out)")
print(
    f"recall at {args.fpr:.0%} FPR: {label_a} {recall_at_fpr(a_pos, a_neg, args.fpr):.3f}, "
    f"{label_b} {recall_at_fpr(b_pos, b_neg, args.fpr):.3f}; they disagree on {disagree:.1%}"
)

results = {}
for label, disc in (
    ("estimated", disagree),
    ("half", disagree / 2),
    ("double", min(1.0, disagree * 2)),
):
    mde, tried = minimum_detectable_effect(
        a_pos, a_neg, disc, args.n_pos, args.n_neg, fpr=args.fpr, n_sims=args.sims, n_boot=args.boot
    )
    results[label] = {
        "discordant": round(disc, 4),
        "mde_points": mde,
        "power_tried": dict(sorted(tried.items())),
    }
    print(f"disagreement {label:9} {disc:6.1%} -> smallest detectable gain: {mde} points")
    print(f"  powers tried (points: power): {results[label]['power_tried']}")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


out = {
    "design": {
        "n_pos": args.n_pos,
        "n_neg": args.n_neg,
        "fpr": args.fpr,
        "power": 0.8,
        "ci": 0.95,
        "sims": args.sims,
        "boot": args.boot,
    },
    "pilot": {
        "pairs": len(recall),
        "positive_rows": len(a_pos),
        "names": len(panel),
        "baseline_recall": recall_at_fpr(a_pos, a_neg, args.fpr),
        "recall_sha256": sha(d / f"{args.tag}_recall.csv"),
        "panel_sha256": sha(d / f"{args.tag}_panel.csv"),
    },
    "results": results,
}
out["design"]["screening_list"] = "primary names only" if args.primary_only else "primary + aliases"
if args.systems:
    out["design"]["pilot"] = f"attacked dev positives, system {label_a} (second system {label_b})"
    suffix = f"_{sys_a}_{sys_b}"
else:
    suffix = "_primary_only" if args.primary_only else ""
suffix += f"_corrected_{args.drop}" if args.panel_labels else ""
(d / f"{args.tag}_power{suffix}.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")

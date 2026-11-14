"""Mean and spread over the final-configuration seeds, plus the freeze record (D-028).

Run:  python scripts/seed_summary.py [--compare-name final_compare] [--models models/enc_f0,...]
Reads data/results/<tag>_<compare-name>.json (scripts/compare_arms.py with one arm per seed, each
against the original baseline) and the models' train_log.json. Prints the per-seed table and the
mean, standard deviation (n - 1), min and max; writes data/results/<tag>_final_summary.json with
those numbers and, per seed, the hashes of triplets and weights and the git commit that trained
it. `--out-name` changes the report stem when summarizing a challenger. Commit the original
`final_summary` file BEFORE the test set is touched: it is the freeze record.
"""

import argparse
import json
from pathlib import Path
from statistics import mean, stdev

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev")
p.add_argument("--compare-name", default="final_compare")
p.add_argument("--models", default="models/enc_f0,models/enc_f1,models/enc_f2")
p.add_argument("--results-dir", default="data/results")
p.add_argument("--out-name", default="final_summary", help="output file stem under results-dir")
args = p.parse_args()

res = Path(args.results_dir)
cmp_ = json.loads((res / f"{args.tag}_{args.compare_name}.json").read_text())
arms = cmp_["arms"]


def spread(xs):
    return {
        "mean": mean(xs), "sd": stdev(xs) if len(xs) > 1 else 0.0, "min": min(xs), "max": max(xs)
    }  # fmt: skip


out = {"baseline": cmp_["baseline"], "seeds": list(arms), "fpr": cmp_["fpr"]}
out["attacked"] = spread([v["attacked"] for v in arms.values()])
out["gain_over_baseline"] = spread([v["gain"] for v in arms.values()])
out["clean_change_points"] = spread([v["clean_change_points"] for v in arms.values()])
attacks = next(iter(arms.values()))["per_attack"]
out["per_attack"] = {a: spread([v["per_attack"][a] for v in arms.values()]) for a in attacks}
out["frozen"] = {}
for m in args.models.split(","):
    log = Path(m) / "train_log.json"
    if log.exists():
        t = json.loads(log.read_text())
        keys = (
            "seed",
            "batch",
            "epochs",
            "lr",
            "triplets_sha256",
            "weights_sha256",
            "base_revision",
            "git_commit",
        )
        out["frozen"][Path(m).name] = {k: t.get(k) for k in keys}

print("| seed system | attacked | gain over baseline (CI) | clean change |\n|---|---|---|---|")
for a, v in arms.items():
    print(
        f"| {a} | {100 * v['attacked']:.1f} | {100 * v['gain']:+.1f} "
        f"({100 * v['ci'][0]:+.1f} to {100 * v['ci'][1]:+.1f}) | {v['clean_change_points']:+.1f} |"
    )
a = out["attacked"]
print(f"\nattacked recall: mean {100 * a['mean']:.1f}, sd {100 * a['sd']:.1f}, "
      f"range {100 * a['min']:.1f} to {100 * a['max']:.1f}")  # fmt: skip
print(f"frozen records found for: {', '.join(out['frozen']) or 'none (train_log.json missing)'}")
(res / f"{args.tag}_{args.out_name}.json").write_text(
    json.dumps(out, indent=2, sort_keys=True) + "\n"
)

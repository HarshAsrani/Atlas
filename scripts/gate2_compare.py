"""Gate 2 primary comparison on one split (GATES.md, D-008, D-016 item 14, D-023).

Run:  python scripts/gate2_compare.py --tag dev --panel-labels data/audit/dev_panel_labels.csv
Best judge variant against the better of {Jaro-Winkler, encoder}, each system at its better of
normalize off/on (chosen here by attacked recall), pooled over attacked positives, recall at the
fixed FPR, paired cluster bootstrap over entities. Case rule (GATES.md): Case A if the gain is at
least T points and the paired CI lower bound is above 0; Case B if the CI includes 0 and the gain
is below 0.6 T, or the CI upper bound is below T; otherwise gray zone. T = max(5, --mde) (D-008).
Runs on three panels (D-023): gate = corrected with high-confidence labels removed; original; all
flagged removed. The pre-declared sensitivity (spelling_variant, typo, partial) is not a gate.
Writes data/results/<tag>_gate2_compare.json. Collision rows are held out.
"""

import argparse
import csv
import json
from pathlib import Path

from atlas.stats import bootstrap_diff, ci, recall_at_fpr, recall_at_fpr_ties

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev")
p.add_argument("--boot", type=int, default=2000)
p.add_argument("--fpr", type=float, default=0.01)
p.add_argument(
    "--mde", type=float, default=5.0, help="smallest detectable gain from the power check"
)
p.add_argument("--panel-labels", required=True)
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--results-dir", default="data/results")
args = p.parse_args()
pairs, res = Path(args.pairs_dir), Path(args.results_dir)
T = max(5.0, args.mde)
BASELINES = ["jw", "jw_norm", "encoder", "encoder_norm"]
JUDGES = ["qwen35_2b", "qwen35_2b_norm", "gpt6_luna", "gpt6_luna_norm"]
SENSITIVITY = {"spelling_variant", "typo", "partial"}


def rows(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


attacked = [r for r in rows(pairs / f"{args.tag}_attacked.csv") if r["collision"] == "False"]
panel0 = [r for r in rows(pairs / f"{args.tag}_panel.csv") if r["collision"] == "False"]
labels = rows(Path(args.panel_labels))


def dropped(sure: tuple) -> set:
    return {r["name_id"] for r in labels if r["same_entity"] == "yes" and r["confidence"] in sure}


PANELS = {
    "gate (drop high)": dropped(("high", "owner")),
    "original": set(),
    "drop all flagged": dropped(("high", "owner", "low")),
}
S = {}
for s in BASELINES + JUDGES:
    with open(res / f"{args.tag}_scores_{s}.csv", newline="") as f:
        S[s] = {r["id"]: float(r["score"]) for r in csv.DictReader(f)}

pct = lambda x: f"{100 * x:.1f}"  # noqa: E731


def case(diff: float, lo: float, hi: float) -> str:
    d, l_, h = 100 * diff, 100 * lo, 100 * hi
    if d >= T and l_ > 0:
        return "A"
    if (l_ <= 0 <= h and d < 0.6 * T) or h < T:
        return "B"
    return "gray zone"


out = {"tag": args.tag, "fpr": args.fpr, "boot": args.boot, "T_points": T, "panels": {}}
for pname, drop in PANELS.items():
    panel = [r for r in panel0 if r["name_id"] not in drop]
    neg_ids = [r["target_id"] or r["name_id"] for r in panel]
    pos_ids = [r["seed_id"] for r in attacked]

    def pull(s, rows_, panel=panel):
        sc = S[s]
        return [sc[r["attacked_id"]] for r in rows_], [sc[r["name_id"]] for r in panel]

    strict = {s: recall_at_fpr_ties(*pull(s, attacked), args.fpr) for s in BASELINES + JUDGES}
    base = max(BASELINES, key=lambda s: strict[s][0])
    best_j = max(JUDGES, key=lambda s: strict[s][0])
    print(
        f"\n## {pname}: {len(panel)} negatives, {len(attacked)} attacked positives, T = {T} points"
    )
    print(
        f"better baseline: {base} ({pct(strict[base][0])}); best judge variant: {best_j} "
        f"({pct(strict[best_j][0])}, ties split at random {pct(strict[best_j][1])})"
    )
    print("| judge variant | recall | vs baseline (paired CI) | case |\n|---|---|---|---|")
    res_p = {"baseline": base, "best_judge": best_j, "judges": {}}
    for j in JUDGES:
        (pa, na), (pb, nb) = pull(j, attacked), pull(base, attacked)
        d = bootstrap_diff(pa, pb, pos_ids, na, nb, neg_ids, args.fpr, args.boot)
        lo, hi = ci(d)
        diff = strict[j][0] - strict[base][0]
        res_p["judges"][j] = {
            "recall": strict[j][0],
            "diff": diff,
            "ci": [lo, hi],
            "case": case(diff, lo, hi),
        }
        print(
            f"| {j}{' (primary)' if j == best_j else ''} | {pct(strict[j][0])} "
            f"| {100 * diff:+.1f} ({100 * lo:+.1f} to {100 * hi:+.1f}) | {case(diff, lo, hi)} |"
        )
    sub = [r for r in attacked if r["category"] in SENSITIVITY]
    (pa, na), (pb, nb) = pull(best_j, sub), pull(base, sub)
    sub_ids = [r["seed_id"] for r in sub]
    d = bootstrap_diff(pa, pb, sub_ids, na, nb, neg_ids, args.fpr, args.boot)
    lo, hi = ci(d)
    diff = recall_at_fpr(pa, na, args.fpr) - recall_at_fpr(pb, nb, args.fpr)
    res_p["sensitivity"] = {"rows": len(sub), "diff": diff, "ci": [lo, hi]}
    print(
        f"pre-declared sensitivity (spelling_variant, typo, partial; {len(sub)} rows): "
        f"{best_j} - {base} = {100 * diff:+.1f} ({100 * lo:+.1f} to {100 * hi:+.1f}); not a gate"
    )
    out["panels"][pname] = res_p

(res / f"{args.tag}_gate2_compare.json").write_text(
    json.dumps(out, indent=2, sort_keys=True) + "\n"
)

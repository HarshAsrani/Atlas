"""Break down saved dev attack errors by shortlist, judge, and selected router.

No model inference or test files. Run: python -m scripts.phase3_dev_attack_failures
"""

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from atlas.evalio import read_rows
from atlas.seeds import load_seeds

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data/results"
OUTPUT = RESULTS / "dev_phase3_attack_failures.json"
INPUTS = {
    "attacks": ROOT / "data/pairs/dev_attacked.csv",
    "xml": ROOT / "data/raw/treasury/sdn_enhanced.xml",
    "candidates": RESULTS / "qwen_d028_1epoch/dev_candidates.csv",
    "d028": RESULTS / "dev_scores_f0w25_norm.csv",
    "mmbert": RESULTS / "mmbert_challenger/dev_scores_mmbert_base_f0w25_norm.csv",
    "qwen1": RESULTS / "qwen_d028_1epoch/dev_scores_qwen35_2b_sft.csv",
    "qwen3": RESULTS / "qwen_d028_3epoch/dev_scores_qwen35_2b_sft.csv",
    "trace": RESULTS / "dev_phase3_router_trace.csv",
    "sweep": RESULTS / "dev_phase3_router_sweep.json",
    "policy": RESULTS / "dev_phase3_router_trace_manifest.json",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scores(path: Path) -> dict[str, float]:
    data = read_rows(path)
    result = {row["id"]: float(row["score"]) for row in data}
    if len(data) != len(result):
        raise ValueError(f"Duplicate score ID in {path}")
    return result


def main(output: Path = OUTPUT) -> None:
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite {output}")
    sweep = json.loads(INPUTS["sweep"].read_text())
    policy = json.loads(INPUTS["policy"].read_text())["policy"]
    if policy["class_balanced_band_fraction"] != 0.3:
        raise ValueError("Selected router is no longer the saved 30% dev band")
    selected = next(
        item
        for item in sweep["router_policies"]["qwen_3epoch"]
        if item["class_balanced_band_fraction_requested"] == 0.3
    )
    thresholds = {
        name: sweep["systems"][name]["threshold"]
        for name in ("d028", "mmbert_f0", "qwen_1epoch", "qwen_3epoch")
    }
    values = {
        "d028": scores(INPUTS["d028"]),
        "mmbert_f0": scores(INPUTS["mmbert"]),
        "qwen_1epoch": scores(INPUTS["qwen1"]),
        "qwen_3epoch": scores(INPUTS["qwen3"]),
    }
    trace = {row["id"]: row for row in read_rows(INPUTS["trace"])}
    names = {
        seed["id"]: {seed["name"], *seed["aliases"]} for seed in load_seeds(str(INPUTS["xml"]))
    }
    shortlists: dict[str, list[str]] = defaultdict(list)
    for row in read_rows(INPUTS["candidates"]):
        if int(row["rank"]) != len(shortlists[row["id"]]) + 1:
            raise ValueError(f"Nonconsecutive shortlist rank for {row['id']}")
        shortlists[row["id"]].append(row["candidate"])

    breakdown: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    attacks = [row for row in read_rows(INPUTS["attacks"]) if row["collision"] == "False"]
    for row in attacks:
        attack, query_id = row["attack"], row["attacked_id"]
        if len(shortlists[query_id]) != 5 or row["seed_id"] not in names:
            raise ValueError(f"Incomplete dev shortlist or target entity for {query_id}")
        target_present = any(name in names[row["seed_id"]] for name in shortlists[query_id])
        flags = {name: scores[query_id] > thresholds[name] for name, scores in values.items()}
        d028_alert, qwen_alert = flags["d028"], flags["qwen_3epoch"]
        route = trace[query_id]
        router_alert = route["status"] == "alert"
        if route["status"] not in {"alert", "clear", "unresolved"}:
            raise ValueError(f"Unexpected route status for {query_id}")
        counts = breakdown[attack]
        counts["n"] += 1
        counts["target_absent_from_top5"] += not target_present
        counts["qwen3_missed_with_target_in_top5"] += target_present and not qwen_alert
        counts["router_missed_with_target_in_top5"] += target_present and not router_alert
        counts["d028_alerted"] += d028_alert
        counts["mmbert_f0_alerted"] += flags["mmbert_f0"]
        counts["qwen1_alerted"] += flags["qwen_1epoch"]
        counts["qwen3_alerted"] += qwen_alert
        counts["router_alerted"] += router_alert
        counts["router_judged"] += route["judge_requested"] == "True"
        counts["router_recovered_from_d028"] += not d028_alert and router_alert
        counts["router_lost_from_d028"] += d028_alert and not router_alert

    result = {}
    for attack, counts in sorted(breakdown.items()):
        n = counts["n"]
        for key, reference in (
            ("d028_alerted", sweep["systems"]["d028"]["per_attack"][attack]),
            ("mmbert_f0_alerted", sweep["systems"]["mmbert_f0"]["per_attack"][attack]),
            ("qwen1_alerted", sweep["systems"]["qwen_1epoch"]["per_attack"][attack]),
            ("qwen3_alerted", sweep["systems"]["qwen_3epoch"]["per_attack"][attack]),
            ("router_alerted", selected["per_attack"][attack]),
        ):
            if abs(counts[key] / n - reference) > 1e-9:
                raise AssertionError(f"{attack}: {key} disagrees with saved dev sweep")
        result[attack] = dict(counts)

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(
            {
                "scope": (
                    "Saved development scores and trace only; no inference or held-out test data"
                ),
                "target_present_definition": (
                    "A top-five candidate is the target entity's primary name or strong alias"
                ),
                "thresholds": thresholds,
                "selected_router_policy": policy,
                "per_attack": result,
                "total_attacked": len(attacks),
                "input_sha256": {
                    str(path.relative_to(ROOT)): sha256(path) for path in INPUTS.values()
                }
                | {"scripts/phase3_dev_attack_failures.py": sha256(Path(__file__))},
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    print(f"Saved {output}: {len(attacks)} attacked dev queries across {len(result)} attacks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    main(parser.parse_args().out)

"""Replay saved dev scores with a symmetric manual-review band; select no policy."""

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data/results"
OUT = RESULTS / "phase3_margin_diagnostic.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def score_units(value: float | str) -> int:
    return round(float(value) * 10_000)


def band_status(score: int, cutoff: int, width: int) -> str:
    if score > cutoff + width:
        return "alert"
    if score < cutoff - width:
        return "clear"
    return "unresolved"


def analyze(kind: str) -> dict:
    paths = {
        "plan": RESULTS / f"phase3_{kind}_repeat_plan.json",
        "gate": RESULTS / f"phase3_{kind}_repeat_report.json",
        "full": RESULTS / f"phase3_vllm_{kind}_full_dev.json",
        "repeats": RESULTS / f"phase3_vllm_{kind}_repeat.json",
        "trace": RESULTS / f"dev_phase3_router_{kind}_trace.csv",
    }
    plan, gate, full, raw = (
        json.loads(paths[name].read_text()) for name in ("plan", "gate", "full", "repeats")
    )
    with paths["trace"].open(newline="") as source:
        trace = list(csv.DictReader(source))
    if gate["status"] != "failed" or len(raw["repeats"]) != 3:
        raise ValueError(f"Expected the recorded three-start {kind} failure")
    cutoff = score_units(plan["policy"]["judge_threshold"])
    ids = plan["query_ids"]
    baseline = full["scores"]["3epoch"]
    values = {
        query_id: [
            score_units(baseline[query_id]),
            *(score_units(start["scores"][query_id]) for start in raw["repeats"]),
        ]
        for query_id in ids
    }
    trace_by_id = {row["id"]: row for row in trace}
    if len(trace_by_id) != len(trace) or any(
        score_units(trace_by_id[query_id]["judge_score"]) != scores[0]
        for query_id, scores in values.items()
    ):
        raise ValueError("Full-dev scores and frozen trace disagree")
    original_flips = {
        item["id"] for start in gate["per_repeat"] for item in start["decision_flips_vs_full_dev"]
    }
    if not original_flips <= values.keys():
        raise ValueError("Gate flip IDs are absent from the fixed repeat plan")

    def unstable(width: int) -> list[str]:
        return [
            query_id
            for query_id, scores in values.items()
            if len({band_status(score, cutoff, width) for score in scores}) > 1
        ]

    def review_counts(width: int) -> dict:
        reviewed = [
            row
            for row in trace
            if row["judge_requested"] == "True"
            and band_status(score_units(row["judge_score"]), cutoff, width) == "unresolved"
        ]
        return {
            "total": len(reviewed),
            "by_kind": {
                name: sum(row["kind"] == name for row in reviewed)
                for name in ("attacked", "clean", "negatives")
            },
        }

    cover = max(abs(score - cutoff) for query_id in original_flips for score in values[query_id])
    distances = sorted({abs(score - cutoff) for scores in values.values() for score in scores})
    stable = next(width for width in distances if not unstable(width))
    return {
        "cutoff": cutoff / 10_000,
        "original_flip_ids": sorted(original_flips),
        "fixed_repeat_query_count": len(ids),
        "routed_full_dev_query_count": sum(row["judge_requested"] == "True" for row in trace),
        "full_dev_query_count": len(trace),
        "original_flip_cover_band": {
            "half_width": cover / 10_000,
            "four_way_disagreement_ids": unstable(cover),
            "full_dev_review_counts": review_counts(cover),
        },
        "smallest_observed_four_way_agreement_band": {
            "half_width": stable / 10_000,
            "full_dev_review_counts": review_counts(stable),
        },
        "input_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in paths.values()},
    }


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUT}")
    result = {
        "status": "dev_repeat_score_diagnostic_only",
        "scope": (
            "Bands fitted to observed restarts; not a selected or independently validated policy"
        ),
        "bf16": analyze("bf16"),
        "fp32": analyze("fp32"),
        "script_sha256": sha256(Path(__file__)),
    }
    OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()

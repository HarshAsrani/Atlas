"""Replay the owner-chosen 30% D-028/Qwen-3 dev policy into a decision trace."""

import csv
import json
from pathlib import Path

from scripts.phase3_dev_router import PAIRS, RESULTS, ROOT, SYSTEMS, score_file, sha256
from scripts.phase3_router_policy import RouterPolicy, decide, needs_judge

from atlas.evalio import dropped_negatives, read_rows

SWEEP = RESULTS / "dev_phase3_router_sweep.json"
TRACE = RESULTS / "dev_phase3_router_trace.csv"
MANIFEST = RESULTS / "dev_phase3_router_trace_manifest.json"
JUDGE = "qwen_3epoch"
BAND = 0.3


def rows_to_trace(rows: list[dict], kind: str, encoder: dict, judge: dict, policy: RouterPolicy):
    id_key = {"clean": "pair_id", "attacked": "attacked_id", "negatives": "name_id"}[kind]
    for row in rows:
        query_id = row[id_key]
        encoder_score = encoder[query_id]
        requested = needs_judge(encoder_score, policy)
        judge_score = judge[query_id] if requested else None
        decision = decide(encoder_score, judge_score, policy)
        yield {
            "id": query_id,
            "kind": kind,
            "attack": row.get("attack", ""),
            "encoder_score": encoder_score,
            "judge_score": "" if judge_score is None else judge_score,
            "status": decision.status,
            "source": decision.source,
            "judge_requested": decision.judge_requested,
        }


def main() -> None:
    for path in (TRACE, MANIFEST):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite {path}")
    sweep = json.loads(SWEEP.read_text())
    for relative, expected in sweep["input_sha256"].items():
        path = ROOT / relative
        if sha256(path) != expected:
            raise ValueError(f"Saved dev sweep input changed: {relative}")
    selected = next(
        row
        for row in sweep["router_policies"][JUDGE]
        if row["class_balanced_band_fraction_requested"] == BAND
    )
    policy = RouterPolicy(
        sweep["systems"]["d028"]["threshold"],
        selected["encoder_band_radius"],
        selected["judge_cutoff"],
        selected["judge_flags_all_routed"],
    )
    dropped = dropped_negatives(ROOT / "data/audit/dev_panel_labels.csv", "high")
    cohorts = {
        "clean": [r for r in read_rows(PAIRS / "dev_recall.csv") if r["collision"] == "False"],
        "attacked": [r for r in read_rows(PAIRS / "dev_attacked.csv") if r["collision"] == "False"],
        "negatives": [
            r
            for r in read_rows(PAIRS / "dev_panel.csv")
            if r["collision"] == "False" and r["name_id"] not in dropped
        ],
    }
    ids = {
        *(r["pair_id"] for r in cohorts["clean"]),
        *(r["attacked_id"] for r in cohorts["attacked"]),
        *(r["name_id"] for r in cohorts["negatives"]),
    }
    encoder = score_file(SYSTEMS["d028"], ids)
    judge = score_file(SYSTEMS[JUDGE], ids)
    trace = [
        item
        for kind, rows in cohorts.items()
        for item in rows_to_trace(rows, kind, encoder, judge, policy)
    ]
    expected = {
        "clean": selected["clean_recall"],
        "attacked": selected["attacked_recall"],
        "negatives": selected["fpr"],
    }
    for kind, rows in cohorts.items():
        actual = sum(item["status"] == "alert" for item in trace if item["kind"] == kind) / len(
            rows
        )
        if abs(actual - expected[kind]) > 1e-12 or len(rows) != sweep["counts"][kind]:
            raise AssertionError(f"Selected trace disagrees with saved sweep for {kind}")
    with TRACE.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(trace[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(trace)
    manifest = {
        "scope": "Dev-only replay; selected for first timing run, not held-out validation",
        "policy": {
            "retriever": "d028_f0w25_norm",
            "judge": JUDGE,
            "class_balanced_band_fraction": BAND,
            "encoder_threshold": policy.encoder_threshold,
            "radius": policy.radius,
            "judge_threshold": policy.judge_threshold,
            "judge_unavailable": "unresolved/manual_review",
        },
        "counts": {kind: len(rows) for kind, rows in cohorts.items()},
        "trace_sha256": sha256(TRACE),
        "sweep_sha256": sha256(SWEEP),
        "script_sha256": sha256(Path(__file__).resolve()),
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(f"Saved {TRACE} and {MANIFEST}")


if __name__ == "__main__":
    main()

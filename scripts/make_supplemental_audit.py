"""Verify supplemental test scores and build the new blind negative-panel audit."""

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/results/supplemental_challengers"
SCORES = BASE / "scores"
AUDIT = ROOT / "data/audit"
MM = tuple(f"mmbert_base_f{s}w25_norm" for s in range(3))
QWEN = ("qwen_sft_1epoch_d028top5", "qwen_sft_3epoch_d028top5")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def rows(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def score_paths(freeze: dict) -> dict[str, Path]:
    return {
        **{s: ROOT / f"data/results/test_scores_{s}.csv" for s in freeze["original_pool_systems"]},
        **{s: SCORES / f"mmbert/test_scores_{s}.csv" for s in MM},
        **{
            QWEN[i]: SCORES / f"qwen_{epoch}epoch/test_scores_qwen35_2b_sft.csv"
            for i, epoch in enumerate((1, 3))
        },
    }


def supplemental_paths() -> list[Path]:
    return sorted(p for p in SCORES.rglob("*") if p.is_file())


def verify_scores(freeze: dict) -> dict[str, Path]:
    expected_ids = {
        r[key]: kind
        for part, key, kind in (
            ("recall", "pair_id", "clean"),
            ("attacked", "attacked_id", "attacked"),
            ("panel", "name_id", "neg"),
        )
        for r in rows(ROOT / f"data/pairs/test_{part}.csv")
    }
    files = score_paths(freeze)
    for system, path in files.items():
        scores = rows(path)
        got = {r["id"]: r["kind"] for r in scores}
        if len(scores) != len(expected_ids) or got != expected_ids:
            raise ValueError(f"Incomplete or duplicate scores for {system}: {path}")
    candidates = rows(SCORES / "qwen_candidates/test_candidates.csv")
    keys = {(r["id"], r["rank"]) for r in candidates}
    if len(candidates) != 5 * len(expected_ids) or keys != {
        (i, str(rank)) for i in expected_ids for rank in range(1, 6)
    }:
        raise ValueError("Incomplete or duplicate D-028 Qwen candidate list")
    for epoch in (1, 3):
        path = SCORES / f"qwen_{epoch}epoch/test_candidates.csv"
        if sha256(path) != sha256(SCORES / "qwen_candidates/test_candidates.csv"):
            raise ValueError(f"Qwen {epoch}-epoch candidate file differs")
        pairs = rows(SCORES / f"qwen_{epoch}epoch/test_judge_qwen35_2b_sft_pairs.csv")
        if len(pairs) != len(keys) or {(r["id"], r["rank"]) for r in pairs} != keys:
            raise ValueError(f"Incomplete or duplicate Qwen {epoch}-epoch pair scores")
        env = json.loads(
            (SCORES / f"qwen_{epoch}epoch/test_judge_qwen35_2b_sft_env.json").read_text()
        )
        if env.get("revision") != freeze["qwen_revision"]:
            raise ValueError(f"Qwen {epoch}-epoch revision differs from freeze")
    for system in MM:
        path = SCORES / f"mmbert/test_matches_{system}.csv"
        matches = rows(path)
        if (
            len(matches) != len(expected_ids)
            or {r["id"]: r["kind"] for r in matches} != expected_ids
        ):
            raise ValueError(f"Incomplete mmBERT match names: {path}")
    return files


def finalize(freeze: dict) -> None:
    path = BASE / "score_manifest.json"
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite {path}")
    files = verify_scores(freeze)
    original = {
        str(p.relative_to(ROOT)): sha256(p)
        for p in files.values()
        if p.is_relative_to(ROOT / "data/results") and not p.is_relative_to(SCORES)
    }
    if any(freeze["sha256"].get(p) != digest for p, digest in original.items()):
        raise ValueError("Original Gate 3 score hash differs from freeze")
    call = json.loads((BASE / "modal_call.json").read_text())
    manifest = {
        "purpose": "Supplemental score freeze before blind audit; no test metrics computed",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "freeze_sha256": sha256(BASE / "freeze.json"),
        "function_call_id": call["function_call_id"],
        "systems": {s: str(p.relative_to(ROOT)) for s, p in files.items()},
        "supplemental_file_sha256": {
            str(p.relative_to(ROOT)): sha256(p) for p in supplemental_paths()
        },
        "original_score_sha256": original,
    }
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(f"Frozen {len(manifest['supplemental_file_sha256'])} supplemental files: {path}")


def audit(freeze: dict) -> None:
    blind = AUDIT / "supplemental_test_pool_review_blind.csv"
    key = AUDIT / "supplemental_test_pool_key.csv"
    owner_review = AUDIT / "supplemental_test_owner_review.csv"
    manifest_path = BASE / "audit_manifest.json"
    if any(p.exists() for p in (blind, key, owner_review, manifest_path)):
        raise FileExistsError("Refusing to overwrite an existing supplemental audit artifact")
    score_manifest = json.loads((BASE / "score_manifest.json").read_text())
    if score_manifest["freeze_sha256"] != sha256(BASE / "freeze.json"):
        raise ValueError("Supplemental freeze changed after scoring")
    for rel, digest in score_manifest["supplemental_file_sha256"].items():
        if sha256(ROOT / rel) != digest:
            raise ValueError(f"Supplemental score artifact changed: {rel}")
    files = verify_scores(freeze)
    panel = {r["name_id"]: r for r in rows(ROOT / "data/pairs/test_panel.csv")}
    negative = {i for i, r in panel.items() if r["collision"] == "False"}
    reviewed = {r["name_id"] for r in rows(AUDIT / "test_panel_labels.csv")}
    flagged = defaultdict(list)
    for system, path in files.items():
        score = {
            r["id"]: float(r["score"])
            for r in rows(path)
            if r["kind"] == "neg" and r["id"] in negative
        }
        values = sorted(set(score.values()))
        threshold = next(
            t for t in values if sum(v > t for v in score.values()) / len(score) <= 0.01
        )
        for name_id, value in score.items():
            if value >= threshold:  # include ties at the threshold for conservative review
                flagged[name_id].append(system)
    todo = sorted(set(flagged) - reviewed)
    original_cands = defaultdict(dict)
    for r in rows(ROOT / "data/results/test_candidates.csv"):
        original_cands[r["id"]][int(r["rank"])] = r["candidate"]
    d028_cands = defaultdict(dict)
    for r in rows(SCORES / "qwen_candidates/test_candidates.csv"):
        d028_cands[r["id"]][int(r["rank"])] = r["candidate"]
    mm_matches = {
        s: {r["id"]: r["match"] for r in rows(SCORES / f"mmbert/test_matches_{s}.csv")} for s in MM
    }
    AUDIT.mkdir(exist_ok=True)
    with blind.open("w", newline="") as f, key.open("w", newline="") as g:
        w, k = csv.writer(f), csv.writer(g)
        w.writerow(
            ["pool_id", "query"]
            + [f"cand{i}" for i in range(1, 14)]
            + ["same_entity (yes/no)", "confidence (high/low)", "note"]
        )
        k.writerow(["pool_id", "name_id", "kind", "flagged_by"])
        for n, name_id in enumerate(todo, 1):
            options = [
                *(original_cands[name_id].get(rank, "") for rank in range(1, 6)),
                *(d028_cands[name_id].get(rank, "") for rank in range(1, 6)),
                *(mm_matches[s][name_id] for s in MM),
            ]
            unique = list(dict.fromkeys(x for x in options if x))
            pool_id = f"S{n:03d}"
            w.writerow(
                [
                    pool_id,
                    panel[name_id]["query"],
                    *unique,
                    *([""] * (13 - len(unique))),
                    "",
                    "",
                    "",
                ]
            )
            k.writerow([pool_id, name_id, panel[name_id]["kind"], " ".join(flagged[name_id])])
    with owner_review.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pool_id", "same_entity", "confidence", "reason"])
        w.writerows((f"S{n:03d}", "", "", "") for n in range(1, len(todo) + 1))
    manifest_path.write_text(
        json.dumps(
            {
                "purpose": (
                    "Blind review of newly pooled supplemental test negatives; no metrics computed"
                ),
                "score_manifest_sha256": sha256(BASE / "score_manifest.json"),
                "original_labels_sha256": sha256(AUDIT / "test_panel_labels.csv"),
                "new_rows": len(todo),
                "blind_sha256": sha256(blind),
                "key_sha256": sha256(key),
                "owner_review_template_sha256": sha256(owner_review),
                "status": "awaiting owner review",
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    print(f"New blind rows: {len(todo)} -> {blind}; key: {key}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("finalize", "audit"))
    args = parser.parse_args()
    frozen = json.loads((BASE / "freeze.json").read_text())
    if args.command == "finalize":
        finalize(frozen)
    else:
        audit(frozen)

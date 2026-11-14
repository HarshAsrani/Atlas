"""Exploratory supplemental test report, gated on the locked owner audit."""

import json
from statistics import mean, stdev

from atlas.attacks import HELD_OUT
from atlas.evalio import dropped_negatives
from atlas.stats import bootstrap_diff, bootstrap_recall, ci, recall_at_fpr, threshold_at_fpr
from make_supplemental_audit import BASE, MM, QWEN, ROOT, rows, score_paths, sha256

FPR = 0.01
BOOT = 2000
BASELINE = "f0w25_norm"
REPORT = BASE / "test_report.json"
LABELS = ROOT / "data/audit/supplemental_test_panel_labels.csv"


def verify_lock() -> dict:
    if REPORT.exists():
        raise FileExistsError(f"Refusing to overwrite {REPORT}")
    lock = json.loads((BASE / "audit_lock_manifest.json").read_text())
    audit = json.loads((BASE / "audit_manifest.json").read_text())
    manifest = json.loads((BASE / "score_manifest.json").read_text())
    freeze = json.loads((BASE / "freeze.json").read_text())
    if lock["status"] != "owner-reviewed supplemental labels locked":
        raise ValueError("Supplemental owner audit is not locked")
    if (
        lock["combined_labels_sha256"] != sha256(LABELS)
        or lock["audit_manifest_sha256"] != sha256(BASE / "audit_manifest.json")
        or lock["owner_review_sha256"]
        != sha256(ROOT / "data/audit/supplemental_test_owner_review.csv")
        or audit["score_manifest_sha256"] != sha256(BASE / "score_manifest.json")
        or manifest["freeze_sha256"] != sha256(BASE / "freeze.json")
    ):
        raise ValueError("Supplemental audit provenance changed")
    for rel, digest in manifest["supplemental_file_sha256"].items():
        if sha256(ROOT / rel) != digest:
            raise ValueError(f"Supplemental score changed after audit: {rel}")
    for rel, digest in manifest["original_score_sha256"].items():
        if sha256(ROOT / rel) != digest or freeze["sha256"][rel] != digest:
            raise ValueError(f"Original Gate 3 score changed after freeze: {rel}")
    return freeze


def spread(values: list[float]) -> dict:
    return {
        "mean": mean(values),
        "sd": stdev(values),
        "min": min(values),
        "max": max(values),
    }


def main() -> None:
    freeze = verify_lock()
    paths = score_paths(freeze)
    systems = (BASELINE, *MM, *QWEN)
    scores = {s: {r["id"]: float(r["score"]) for r in rows(paths[s])} for s in systems}
    clean = [r for r in rows(ROOT / "data/pairs/test_recall.csv") if r["collision"] == "False"]
    attacked = [r for r in rows(ROOT / "data/pairs/test_attacked.csv") if r["collision"] == "False"]
    all_negative = [
        r for r in rows(ROOT / "data/pairs/test_panel.csv") if r["collision"] == "False"
    ]
    result = {
        "purpose": (
            "Exploratory supplemental challenger comparison; original Gate 3 remains primary"
        ),
        "fpr": FPR,
        "bootstrap_replicates": BOOT,
        "threshold_rule": "flag score strictly above threshold",
        "score_manifest_sha256": sha256(BASE / "score_manifest.json"),
        "audit_lock_manifest_sha256": sha256(BASE / "audit_lock_manifest.json"),
        "panels": {},
    }
    for panel_name, dropped in (
        ("original", set()),
        ("corrected_high", dropped_negatives(LABELS, "high")),
        ("corrected_all", dropped_negatives(LABELS, "all")),
    ):
        negatives = [r for r in all_negative if r["name_id"] not in dropped]
        pos_ids = [r["seed_id"] for r in attacked]
        neg_ids = [r["target_id"] or r["name_id"] for r in negatives]
        parts = {
            s: {
                "clean": [scores[s][r["pair_id"]] for r in clean],
                "attacked": [scores[s][r["attacked_id"]] for r in attacked],
                "negative": [scores[s][r["name_id"]] for r in negatives],
            }
            for s in systems
        }
        panel = {"negative_count": len(negatives), "systems": {}, "comparisons": {}}
        for s in systems:
            p = parts[s]
            threshold = threshold_at_fpr(p["negative"], FPR)
            panel["systems"][s] = {
                "threshold": threshold,
                "clean_recall": recall_at_fpr(p["clean"], p["negative"], FPR),
                "clean_ci_95": ci(
                    bootstrap_recall(
                        p["clean"],
                        [r["seed_id"] for r in clean],
                        p["negative"],
                        neg_ids,
                        FPR,
                        BOOT,
                    )
                ),
                "attacked_recall": recall_at_fpr(p["attacked"], p["negative"], FPR),
                "attacked_ci_95": ci(
                    bootstrap_recall(p["attacked"], pos_ids, p["negative"], neg_ids, FPR, BOOT)
                ),
                "per_attack": {
                    attack: {
                        "rows": len(group),
                        "held_out_of_training": attack in HELD_OUT,
                        "recall": sum(scores[s][r["attacked_id"]] > threshold for r in group)
                        / len(group),
                    }
                    for attack in dict.fromkeys(r["attack"] for r in attacked)
                    if (group := [r for r in attacked if r["attack"] == attack])
                },
                "held_out_attacked_recall": (
                    sum(
                        scores[s][r["attacked_id"]] > threshold
                        for r in attacked
                        if r["attack"] in HELD_OUT
                    )
                    / sum(r["attack"] in HELD_OUT for r in attacked)
                ),
            }
        for arm, baseline in (
            *((s, BASELINE) for s in (*MM, *QWEN)),
            (QWEN[1], QWEN[0]),
        ):
            a, b = parts[arm], parts[baseline]
            panel["comparisons"][f"{arm}_minus_{baseline}"] = {
                "difference": panel["systems"][arm]["attacked_recall"]
                - panel["systems"][baseline]["attacked_recall"],
                "ci_95": ci(
                    bootstrap_diff(
                        a["attacked"],
                        b["attacked"],
                        pos_ids,
                        a["negative"],
                        b["negative"],
                        neg_ids,
                        FPR,
                        BOOT,
                    )
                ),
            }
        panel["mmbert_seed_summary"] = {
            "attacked_recall": spread([panel["systems"][s]["attacked_recall"] for s in MM]),
            "clean_recall": spread([panel["systems"][s]["clean_recall"] for s in MM]),
        }
        result["panels"][panel_name] = panel
        print(
            panel_name,
            "mmBERT mean",
            f"{100 * panel['mmbert_seed_summary']['attacked_recall']['mean']:.1f}%",
            "Qwen 1/3",
            *(f"{100 * panel['systems'][s]['attacked_recall']:.1f}%" for s in QWEN),
        )
    REPORT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(f"wrote {REPORT}")


if __name__ == "__main__":
    main()

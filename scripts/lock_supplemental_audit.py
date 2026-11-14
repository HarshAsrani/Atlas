"""Lock owner-reviewed supplemental negatives before any test metric is computed."""

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "data/audit"
BASE = ROOT / "data/results/supplemental_challengers"
BLIND = AUDIT / "supplemental_test_pool_review_blind.csv"
KEY = AUDIT / "supplemental_test_pool_key.csv"
REVIEW = AUDIT / "supplemental_test_owner_review.csv"
ORIGINAL = AUDIT / "test_panel_labels.csv"
LABELS = AUDIT / "supplemental_test_panel_labels.csv"
LOCK = BASE / "audit_lock_manifest.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def main() -> None:
    if LABELS.exists() or LOCK.exists():
        raise FileExistsError("Supplemental audit is already locked")
    manifest = json.loads((BASE / "audit_manifest.json").read_text())
    if (
        sha256(BLIND) != manifest["blind_sha256"]
        or sha256(KEY) != manifest["key_sha256"]
        or sha256(ORIGINAL) != manifest["original_labels_sha256"]
        or sha256(BASE / "score_manifest.json") != manifest["score_manifest_sha256"]
    ):
        raise ValueError("Frozen audit inputs changed")
    key = rows(KEY)
    review = rows(REVIEW)
    if len(review) != len(key) or [r["pool_id"] for r in review] != [r["pool_id"] for r in key]:
        raise ValueError("Owner review IDs do not match the blind pool")
    labels = rows(ORIGINAL)
    known_ids = {r["name_id"] for r in labels}
    for source, answer in zip(key, review, strict=True):
        if answer["same_entity"] not in ("yes", "no"):
            raise ValueError(f"Missing yes/no label for {answer['pool_id']}")
        if answer["confidence"] not in ("high", "low") or not answer["reason"].strip():
            raise ValueError(f"Missing confidence/reason for {answer['pool_id']}")
        if source["name_id"] in known_ids:
            raise ValueError(f"Already reviewed name ID in supplemental pool: {source['name_id']}")
        known_ids.add(source["name_id"])
        labels.append(
            {
                "name_id": source["name_id"],
                "same_entity": answer["same_entity"],
                "confidence": answer["confidence"],
                "source": "owner",
                "reason": answer["reason"].strip(),
            }
        )
    with LABELS.open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["name_id", "same_entity", "confidence", "source", "reason"]
        )
        writer.writeheader()
        writer.writerows(labels)
    LOCK.write_text(
        json.dumps(
            {
                "status": "owner-reviewed supplemental labels locked",
                "new_reviewed_rows": len(review),
                "owner_review_sha256": sha256(REVIEW),
                "combined_labels_sha256": sha256(LABELS),
                "audit_manifest_sha256": sha256(BASE / "audit_manifest.json"),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    print(f"Locked {len(review)} new owner-reviewed labels: {LABELS}")


if __name__ == "__main__":
    main()

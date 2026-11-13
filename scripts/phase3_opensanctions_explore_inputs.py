"""Extract only sealed exploratory captions for later name-only inference."""

import csv
import json
from pathlib import Path

from scripts.phase3_dev_router import sha256
from scripts.phase3_opensanctions_components import rows
from scripts.phase3_opensanctions_explore_split import PAIRS, PRIVATE_OUT, PUBLIC_OUT, ROOT

OUT = ROOT / "data/private/opensanctions_pairs_exploratory_inputs.csv"
MANIFEST = ROOT / "data/results/phase3_opensanctions_exploratory_inputs_manifest.json"


def main() -> None:
    if OUT.exists() or MANIFEST.exists():
        raise FileExistsError("Refusing to overwrite exploratory inference inputs")
    split = json.loads(PRIVATE_OUT.read_text())
    freeze = json.loads(PUBLIC_OUT.read_text())
    if (
        freeze["private_split_sha256"] != sha256(PRIVATE_OUT)
        or freeze["input_sha256"]["pairs_json_gz"] != sha256(PAIRS)
        or freeze["exploratory_count"] != 2000
    ):
        raise ValueError("The score-blind split or source changed")
    indexed = {r["row_number"]: r["pair_id"] for r in split["exploratory_rows"]}
    if len(indexed) != 2000:
        raise ValueError("Exploratory source row IDs are duplicated")
    found = {}
    for number, row in rows(PAIRS):
        if number in indexed:
            found[number] = (row["left"]["caption"], row["right"]["caption"])
    if found.keys() != indexed.keys():
        raise ValueError("Exploratory captions are missing")
    with OUT.open("w", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(("pair_id", "left_caption", "right_caption"))
        for item in split["exploratory_rows"]:
            writer.writerow((item["pair_id"], *found[item["row_number"]]))
    MANIFEST.write_text(
        json.dumps(
            {
                "status": "score_blind_name_only_inference_inputs_ready",
                "scope": "Ignored gated caption CSV; no labels or metadata in inference input",
                "pair_count": 2000,
                "input_sha256": {
                    "private_split": sha256(PRIVATE_OUT),
                    "split_manifest": sha256(PUBLIC_OUT),
                    "pairs_json_gz": sha256(PAIRS),
                },
                "private_caption_csv_sha256": sha256(OUT),
                "script_sha256": sha256(Path(__file__)),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    print(f"Saved {len(indexed)} name-only exploratory inputs")


if __name__ == "__main__":
    main()

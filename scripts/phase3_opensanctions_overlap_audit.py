"""Compare blocked Atlas-name overlap against exhaustive search on fixed captions."""

import json
from pathlib import Path

from rapidfuzz import fuzz, process
from scripts.phase3_dev_router import sha256
from scripts.phase3_opensanctions_components import rows
from scripts.phase3_opensanctions_overlap import FUZZY_THRESHOLD, AtlasOverlap, forms
from scripts.phase3_opensanctions_pairs_select import OUT as SELECTION
from scripts.phase3_opensanctions_pairs_select import SOURCE_SHA256, XML

from atlas.seeds import load_seeds

ROOT = Path(__file__).resolve().parents[1]
PAIRS = ROOT / "data/private/opensanctions_pairs_v1.json.gz"
OUT = ROOT / "data/results/phase3_opensanctions_overlap_audit.json"
SAMPLE_PAIRS = 120


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUT}")
    if sha256(PAIRS) != SOURCE_SHA256:
        raise ValueError("Pinned Pairs v1 archive hash differs")
    selection = json.loads(SELECTION.read_text())
    sample = sorted(selection["selected_rows"], key=lambda item: item["pair_id"])[:SAMPLE_PAIRS]
    if (
        selection["status"] != "candidate_selection_pending_score_blind_review"
        or len(sample) != SAMPLE_PAIRS
    ):
        raise ValueError("The score-blind candidate selection is incomplete")
    wanted = {item["row_number"] for item in sample}
    source = {number: row for number, row in rows(PAIRS) if number in wanted}
    if set(source) != wanted:
        raise ValueError("Sampled source rows are missing")
    seeds = load_seeds(str(XML))
    index = AtlasOverlap(
        [
            name
            for seed in seeds
            for name in (
                seed["name"],
                *seed["aliases"],
                *seed["weak_aliases"],
                *seed["native_names"],
            )
        ]
    )
    missed = []
    for item in sample:
        row = source[item["row_number"]]
        for side in ("left", "right"):
            caption = row[side]["caption"]
            blocked = index.match([caption]) is not None
            exhaustive = any(
                process.extractOne(
                    form,
                    index.values,
                    scorer=fuzz.WRatio,
                    score_cutoff=FUZZY_THRESHOLD,
                )
                for form in forms(caption)
                if len(form) >= 4
            )
            if exhaustive and not blocked:
                missed.append({"pair_id": item["pair_id"], "side": side})
    report = {
        "status": "passed" if not missed else "failed",
        "scope": "Score-free exhaustive WRatio spot check on captions only; "
        "not a proof for every alias",
        "sample_pairs": SAMPLE_PAIRS,
        "sample_captions": 2 * SAMPLE_PAIRS,
        "missed_high_similarity_hits": missed,
        "input_sha256": {
            "pairs_json_gz": SOURCE_SHA256,
            "candidate_selection": sha256(SELECTION),
            "atlas_xml": sha256(XML),
        },
        "script_sha256": sha256(Path(__file__)),
    }
    OUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved overlap spot check: {report['status']}, {len(missed)} misses")


if __name__ == "__main__":
    main()

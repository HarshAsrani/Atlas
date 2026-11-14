"""Score fixed name pairs without reading their labels or the sealed holdout."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

from rapidfuzz import fuzz
from rapidfuzz.distance import JaroWinkler

from atlas.seeds import norm_key

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data/private/opensanctions_pairs_exploratory_inputs.csv"
INPUT_MANIFEST = ROOT / "data/results/phase3_opensanctions_exploratory_inputs_manifest.json"
QWEN_PIN = ROOT / "data/results/qwen_base_reference.json"
METHODS = (
    "jaro_winkler",
    "token_set",
    "d028_encoder",
    "mmbert_encoder",
    "qwen_zero_shot",
    "qwen_one_epoch",
    "qwen_three_epoch",
)
ENCODERS = {"d028_encoder": "enc_f0", "mmbert_encoder": "mmbert_base_f0"}
ADAPTERS = {
    "qwen_zero_shot": None,
    "qwen_one_epoch": "judge_sft",
    "qwen_three_epoch": "judge_sft_3epoch_seed0",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_pairs(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != ["pair_id", "left_caption", "right_caption"]:
            raise ValueError("Expected the fixed label-free caption CSV")
        pairs = list(reader)
    if len(pairs) != 2000 or len({row["pair_id"] for row in pairs}) != 2000:
        raise ValueError("Expected 2,000 distinct exploratory pairs")
    if any(not row["left_caption"] or not row["right_caption"] for row in pairs):
        raise ValueError("Exploratory caption is empty")
    return pairs


def scores(method: str, pairs: list[dict[str, str]], model_root: Path, device: str) -> list[float]:
    names = [(row["left_caption"], row["right_caption"]) for row in pairs]
    if method == "jaro_winkler":
        return [JaroWinkler.similarity(norm_key(left), norm_key(right)) for left, right in names]
    if method == "token_set":
        return [
            fuzz.token_set_ratio(norm_key(left), norm_key(right)) / 100 for left, right in names
        ]
    if method in ENCODERS:
        from atlas.encoder import encode, load

        tok, model, actual_device = load(str(model_root / ENCODERS[method]), device)
        vectors = encode(tok, model, [name for pair in names for name in pair], actual_device)
        return (vectors[::2] * vectors[1::2]).sum(dim=1).tolist()
    if method in ADAPTERS:
        from atlas.judge import load_local, local_scores

        pin = json.loads(QWEN_PIN.read_text())
        if pin["revision"] != pin["tokenizer_revision"]:
            raise ValueError("Qwen model and tokenizer pins differ")
        adapter = ADAPTERS[method]
        tok, model, actual_device = load_local(
            pin["model_id"],
            device,
            str(model_root / adapter) if adapter else None,
            pin["revision"],
        )
        return local_scores(names, tok, model, actual_device, batch=16)
    raise ValueError(f"Method outside fixed comparison: {method}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--method", choices=METHODS, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--device", choices=("cuda", "mps", "cpu"), default="cuda")
    args = parser.parse_args()
    from scripts.phase3_opensanctions_explore_freeze import OUT as FREEZE
    from scripts.phase3_opensanctions_explore_freeze import verify

    verify(json.loads(FREEZE.read_text()))
    if args.out.exists():
        raise FileExistsError(f"Refusing to overwrite {args.out}")
    manifest = json.loads(INPUT_MANIFEST.read_text())
    if sha256(INPUT) != manifest["private_caption_csv_sha256"]:
        raise ValueError("Exploratory captions changed after preparation")
    pairs = read_pairs(INPUT)
    values = scores(args.method, pairs, ROOT / "models", args.device)
    if len(values) != len(pairs):
        raise ValueError("Scorer returned an incomplete result")
    if any(not math.isfinite(value) for value in values):
        raise ValueError("Scorer returned a non-finite value")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(("pair_id", "score"))
        writer.writerows(
            (pair["pair_id"], repr(float(score))) for pair, score in zip(pairs, values, strict=True)
        )
    print(f"Saved {len(values)} label-free {args.method} pair scores")


if __name__ == "__main__":
    main()

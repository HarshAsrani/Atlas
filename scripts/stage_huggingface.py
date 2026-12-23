"""Build local Hugging Face release candidates from verified artifacts."""

import argparse
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_GROUPS = {
    **{f"enc_f{i}": "d028" for i in range(3)},
    **{f"mmbert_base_f{i}": "mmbert" for i in range(3)},
    "judge_sft": "qwen",
    "judge_sft_3epoch_seed0": "qwen",
}


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def stage(root: Path, output: Path) -> tuple[int, int]:
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite {output}")
    model_manifest = root / "data/results/release_model_artifact_manifest.json"
    dataset_manifest = root / "huggingface/dataset_manifest.json"
    model_files = json.loads(model_manifest.read_text())["files"]
    dataset_files = json.loads(dataset_manifest.read_text())["files"]
    copies = []
    seen_models = set()
    for name, details in model_files.items():
        parts = Path(name).parts
        if len(parts) != 3 or parts[0] != "models" or parts[1] not in MODEL_GROUPS:
            raise ValueError(f"Unexpected model artifact path: {name}")
        seen_models.add(parts[1])
        copies.append((root / name, Path(MODEL_GROUPS[parts[1]]) / parts[1] / parts[2], details))
    if seen_models != set(MODEL_GROUPS):
        raise ValueError("The model manifest must cover all eight saved artifacts")
    for name, details in dataset_files.items():
        parts = Path(name).parts
        if len(parts) != 3 or parts[:2] not in {
            ("data", "splits"),
            ("data", "pairs"),
            ("data", "train"),
            ("data", "audit"),
        }:
            raise ValueError(f"Unexpected benchmark artifact path: {name}")
        copies.append((root / name, Path("dataset") / name, details))
    if not dataset_files:
        raise ValueError("The benchmark manifest is empty")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".atlas-huggingface-", dir=output.parent) as tmp:
        staged = Path(tmp) / "release"
        staged.mkdir()
        for source, relative, details in copies:
            if source.stat().st_size != details["bytes"] or digest(source) != details["sha256"]:
                raise ValueError(f"Artifact does not match manifest: {source}")
            target = staged / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            if digest(target) != details["sha256"]:
                raise ValueError(f"Copied artifact does not match manifest: {relative}")
        for group in ("d028", "mmbert", "qwen", "dataset"):
            target = staged / group
            target.mkdir(exist_ok=True)
            shutil.copy2(root / f"huggingface/{group}/README.md", target / "README.md")
        for group in ("d028", "mmbert", "qwen"):
            shutil.copy2(model_manifest, staged / group / "artifact_manifest.json")
            shutil.copy2(root / "LICENSE", staged / group / "LICENSE")
            for notice in (root / "huggingface" / group).glob("UPSTREAM_*"):
                shutil.copy2(notice, staged / group / notice.name)
        shutil.copy2(dataset_manifest, staged / "dataset/artifact_manifest.json")
        shutil.copy2(root / "data/LICENSE.md", staged / "dataset/data/LICENSE.md")
        staged.rename(output)
    return len(model_files), len(dataset_files)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "data/private/huggingface-release")
    args = parser.parse_args()
    models, dataset = stage(ROOT, args.out.resolve())
    print(f"Staged {models} model files and {dataset} benchmark files in {args.out.resolve()}")
    print("Local candidates only; this command does not upload to the Hub.")


if __name__ == "__main__":
    main()

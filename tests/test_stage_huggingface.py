import hashlib
import json

import pytest
from scripts.stage_huggingface import MODEL_GROUPS, stage


def test_stage_checks_hashes_and_never_overwrites(tmp_path):
    for folder in ("data/results", "data/pairs", "huggingface"):
        (tmp_path / folder).mkdir(parents=True, exist_ok=True)
    model_files = {}
    for folder in MODEL_GROUPS:
        path = tmp_path / "models" / folder / "weights"
        path.parent.mkdir(parents=True)
        path.write_bytes(folder.encode())
        model_files[str(path.relative_to(tmp_path))] = {
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    (tmp_path / "data/results/release_model_artifact_manifest.json").write_text(
        json.dumps({"files": model_files})
    )
    data = tmp_path / "data/pairs/test.csv"
    data.write_bytes(b"test")
    (tmp_path / "huggingface/dataset_manifest.json").write_text(
        json.dumps(
            {
                "files": {
                    "data/pairs/test.csv": {
                        "bytes": 4,
                        "sha256": hashlib.sha256(b"test").hexdigest(),
                    }
                }
            }
        )
    )
    (tmp_path / "data/LICENSE.md").write_text("license")
    (tmp_path / "LICENSE").write_text("apache")
    for group in ("d028", "mmbert", "qwen", "dataset"):
        path = tmp_path / "huggingface" / group
        path.mkdir()
        (path / "README.md").write_text(group)
    (tmp_path / "huggingface/mmbert/UPSTREAM_MMBERT_LICENSE").write_text("mit notice")
    output = tmp_path / "staged"
    assert stage(tmp_path, output) == (8, 1)
    assert (output / "dataset/data/pairs/test.csv").read_bytes() == b"test"
    assert (output / "mmbert/UPSTREAM_MMBERT_LICENSE").read_text() == "mit notice"
    for group in ("d028", "mmbert", "qwen"):
        assert (output / group / "LICENSE").read_text() == "apache"
    with pytest.raises(FileExistsError):
        stage(tmp_path, output)
    data.write_bytes(b"fail")
    with pytest.raises(ValueError, match="does not match manifest"):
        stage(tmp_path, tmp_path / "bad-stage")
    assert not (tmp_path / "bad-stage").exists()

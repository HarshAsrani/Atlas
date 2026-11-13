"""The remote image verifies only the files intentionally uploaded to it."""

import hashlib

import pytest
from scripts.modal_phase3_transformers_repeat import verify_files
from scripts.phase3_transformers_repeat_plan import PACKAGES, REMOTE_UPLOAD


def test_remote_hash_check_does_not_require_local_only_dev_csv(tmp_path):
    assert not any(
        name.startswith("data/pairs/") or "test" in name or "opensanctions" in name
        for name in REMOTE_UPLOAD
    )
    uploaded = [
        name
        for name in REMOTE_UPLOAD
        if name != "data/results/phase3_transformers_repeat_plan.json"
    ]
    uploaded.append("models/judge_sft_3epoch_seed0/adapter_config.json")
    hashes = {}
    for name in uploaded:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name)
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    hashes["data/pairs/dev_attacked.csv"] = "local-only-hash"
    plan = {"image_packages": PACKAGES, "file_sha256": hashes}

    verify_files(tmp_path, plan, uploaded_only=True)
    with pytest.raises(ValueError, match="dev_attacked.csv"):
        verify_files(tmp_path, plan)

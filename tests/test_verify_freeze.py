import hashlib

import pytest
from scripts.verify_freeze import verify


def test_freeze_uses_historical_configs_and_detects_changes(tmp_path):
    (tmp_path / "provenance").mkdir()
    frozen = tmp_path / "provenance/Makefile.frozen"
    frozen.write_bytes(b"original")
    (tmp_path / "Makefile").write_bytes(b"new")
    expected = {
        "Makefile": hashlib.sha256(b"original").hexdigest(),
        "models/seed/model.safetensors": hashlib.sha256(b"model").hexdigest(),
    }
    assert verify(tmp_path, expected, allow_missing_models=True) == (1, 1)
    with pytest.raises(ValueError, match="missing: models/"):
        verify(tmp_path, expected)
    frozen.write_bytes(b"changed")
    with pytest.raises(ValueError, match="hash mismatch: Makefile"):
        verify(tmp_path, expected, allow_missing_models=True)

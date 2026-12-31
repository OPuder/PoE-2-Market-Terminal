import hashlib
import zipfile

import pytest

from launcher import _safe_extract, _version_tuple


def test_version_tuple_compares_semantic_versions():
    assert _version_tuple("v0.1.12") > _version_tuple("v0.1.9")
    assert _version_tuple("0.2.0") > _version_tuple("v0.1.99")


def test_version_tuple_rejects_unexpected_format():
    with pytest.raises(ValueError):
        _version_tuple("latest")


def test_safe_extract_rejects_parent_traversal(tmp_path):
    archive = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("../outside.txt", "not allowed")

    destination = tmp_path / "staging"
    destination.mkdir()
    with pytest.raises(ValueError):
        _safe_extract(archive, destination)
    assert not (tmp_path / "outside.txt").exists()

from __future__ import annotations

import hashlib
import io

import pytest

from quantatrade import data_loader


def test_existing_local_dataset_is_preferred_without_network(tmp_path, monkeypatch):
    local = tmp_path / "RELIANCE_NS.csv"
    local.write_bytes(b"local dataset")
    monkeypatch.setattr(data_loader, "urlopen", lambda *args, **kwargs: pytest.fail("unexpected download"))

    assert data_loader.ensure_dataset(local, url="https://example.invalid/data.csv") == local
    assert local.read_bytes() == b"local dataset"


def test_verified_download_is_installed_atomically(tmp_path, monkeypatch):
    destination = tmp_path / "nested" / "RELIANCE_NS.csv"
    content = b"synthetic mocked CSV bytes"
    expected = hashlib.sha256(content).hexdigest().upper()
    monkeypatch.setattr(data_loader, "EXPECTED_DATA_SHA256", expected)
    calls = []

    def mocked_urlopen(url, timeout):
        calls.append((url, timeout))
        return io.BytesIO(content)

    monkeypatch.setattr(data_loader, "urlopen", mocked_urlopen)
    result = data_loader.ensure_dataset(destination, url="https://example.test/pinned.csv", timeout=12)

    assert result == destination
    assert destination.read_bytes() == content
    assert calls == [("https://example.test/pinned.csv", 12)]
    assert list(destination.parent.iterdir()) == [destination]


def test_hash_mismatch_is_rejected_and_temporary_file_removed(tmp_path, monkeypatch):
    destination = tmp_path / "RELIANCE_NS.csv"
    monkeypatch.setattr(data_loader, "EXPECTED_DATA_SHA256", "0" * 64)
    monkeypatch.setattr(data_loader, "urlopen", lambda *args, **kwargs: io.BytesIO(b"wrong bytes"))

    with pytest.raises(RuntimeError, match="failed SHA-256 verification"):
        data_loader.ensure_dataset(destination, url="https://example.test/data.csv")

    assert not destination.exists()
    assert list(tmp_path.iterdir()) == []


def test_missing_url_has_actionable_error_and_network_failure_is_reported(tmp_path, monkeypatch):
    monkeypatch.delenv("QUANTX_DATA_URL", raising=False)
    with pytest.raises(FileNotFoundError, match="Set QUANTX_DATA_URL"):
        data_loader.ensure_dataset(tmp_path / "RELIANCE_NS.csv", url=None)

    def fail_network(*args, **kwargs):
        raise OSError("offline")

    monkeypatch.setattr(data_loader, "urlopen", fail_network)
    with pytest.raises(RuntimeError, match="offline"):
        data_loader.ensure_dataset(
            tmp_path / "RELIANCE_NS.csv", url="https://example.test/data.csv"
        )
    assert list(tmp_path.iterdir()) == []


def test_environment_url_is_used_when_argument_is_omitted(tmp_path, monkeypatch):
    content = b"environment configured content"
    monkeypatch.setattr(
        data_loader, "EXPECTED_DATA_SHA256", hashlib.sha256(content).hexdigest().upper()
    )
    monkeypatch.setenv("QUANTX_DATA_URL", "https://example.test/from-env.csv")
    calls = []

    def mocked_urlopen(url, timeout):
        calls.append(url)
        return io.BytesIO(content)

    monkeypatch.setattr(data_loader, "urlopen", mocked_urlopen)
    result = data_loader.ensure_dataset(tmp_path / "RELIANCE_NS.csv")

    assert result.read_bytes() == content
    assert calls == ["https://example.test/from-env.csv"]

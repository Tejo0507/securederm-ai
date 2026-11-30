"""A failed write must not leave a truncated image behind."""

import pytest

from web_backend.routers import hospital_router


class _FullDisk:
    """A file that accepts a few bytes and then runs out of space."""

    def __init__(self, path):
        self.path = path

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def write(self, content):
        self.path.write_bytes(content[:3])
        raise OSError(28, "No space left on device")


def test_a_partial_file_is_removed(tmp_path, monkeypatch):
    dest = tmp_path / "image.png"
    monkeypatch.setattr(
        hospital_router, "open", lambda path, mode: _FullDisk(path), raising=False
    )

    with pytest.raises(OSError):
        hospital_router._store(dest, b"complete image bytes")

    assert not dest.exists()


def test_a_successful_write_keeps_the_file(tmp_path):
    dest = tmp_path / "image.png"

    hospital_router._store(dest, b"complete image bytes")

    assert dest.read_bytes() == b"complete image bytes"

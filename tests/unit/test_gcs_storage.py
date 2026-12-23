"""GCSBucket builds its client on first use, not at app boot."""

from __future__ import annotations

import sys
import types

import pytest

from helpers.storage import GCSBucket

pytestmark = pytest.mark.unit


class _Blob:
    def exists(self):
        return True


class _Bucket:
    def blob(self, _name):
        return _Blob()


def _fake_gcs(monkeypatch):
    built = []

    class _Client:
        def __init__(self):
            built.append(self)

        def bucket(self, _name):
            return _Bucket()

    module = types.ModuleType("google.cloud.storage")
    module.Client = _Client  # ty: ignore[missing-attribute]  # ModuleType has no static attrs; this IS the fake module's API
    monkeypatch.setitem(sys.modules, "google.cloud.storage", module)
    return built


def test_constructing_the_storage_builds_no_client(monkeypatch):
    built = _fake_gcs(monkeypatch)

    GCSBucket("bucket")

    assert built == []


def test_the_first_use_builds_one_client_and_later_uses_share_it(monkeypatch):
    built = _fake_gcs(monkeypatch)
    storage = GCSBucket("bucket")

    assert storage.exists("audio/a.mp3")
    assert storage.exists("audio/b.mp3")

    assert len(built) == 1


def _listing(monkeypatch, *answers):
    """A bucket whose listings give `answers` in turn (an exception is raised), and a clock to move."""
    from helpers.storage import _gcs

    clock = types.SimpleNamespace(now=1000.0)
    monkeypatch.setattr(_gcs, "monotonic", lambda: clock.now)
    remaining = list(answers)

    class _Client:
        def bucket(self, _name):
            return _Bucket()

        def list_blobs(self, _bucket, prefix, **_kwargs):
            answer = remaining.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return [types.SimpleNamespace(name=prefix + name) for name in answer]

    monkeypatch.setattr(GCSBucket, "_client", _Client())
    storage = GCSBucket("bucket")
    return storage, clock, remaining


def test_a_listing_is_reused_until_it_is_too_old(monkeypatch):
    storage, clock, _remaining = _listing(monkeypatch, ["a.mp3"], ["a.mp3", "b.mp3"])

    assert storage.names("audio/") == {"a.mp3"}
    clock.now += 60
    assert storage.names("audio/") == {"a.mp3"}
    clock.now += 600
    assert storage.names("audio/") == {"a.mp3", "b.mp3"}


def test_a_failed_listing_keeps_the_last_one(monkeypatch):
    storage, clock, _remaining = _listing(monkeypatch, ["a.mp3"], RuntimeError("down"))
    storage.names("audio/")
    clock.now += 600

    assert storage.names("audio/") == {"a.mp3"}


def test_a_first_listing_that_fails_says_so(monkeypatch):
    storage, _clock, _remaining = _listing(monkeypatch, RuntimeError("down"))

    with pytest.raises(RuntimeError):
        storage.names("audio/")

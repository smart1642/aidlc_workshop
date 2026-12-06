"""kg/presence.py: S3 read + TTL cache + bundle copy (08-graph.md 11.2, D-079)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from kg import presence as P
from rqa_common.errors import ConfigError, UnavailableError

pytestmark = pytest.mark.py39

GOOD: dict[str, Any] = {
    "schema_version": "1.0",
    "generated_at": "2026-12-04T09:00:00Z",
    "run_id": "ingest-2026-12-04",
    "nodes": {"Clause": 3},
    "edges": {"SUPERSEDES": 1},
}


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


class Source:
    def __init__(self, data: Any) -> None:
        self.data = data
        self.calls = 0

    def __call__(self) -> bytes:
        self.calls += 1
        if isinstance(self.data, Exception):
            raise self.data
        out: bytes = self.data
        return out


def blob(value: Any) -> bytes:
    return json.dumps(value).encode("utf-8")


def test_reads_once_within_the_ttl_then_again() -> None:
    clock, s3 = Clock(), Source(blob(GOOD))
    cache = P.PresenceCache(s3, ttl_s=300, clock=clock)
    assert cache.get() == GOOD
    clock.t = 299
    assert cache.get() == GOOD
    assert s3.calls == 1
    clock.t = 300
    cache.get()
    assert s3.calls == 2
    assert cache.source == "s3"


def test_failed_read_uses_the_bundle_copy() -> None:
    clock = Clock()
    bundle = dict(GOOD, run_id="ingest-2026-12-01")
    cache = P.PresenceCache(
        Source(UnavailableError("s3 down")), ttl_s=300, fallback=Source(blob(bundle)), clock=clock
    )
    assert cache.get() == bundle
    assert cache.source == "bundle"


def test_broken_object_falls_back_and_none_without_a_copy() -> None:
    cache = P.PresenceCache(Source(blob(dict(GOOD, nodes={"Article": 1}))), ttl_s=300)
    assert cache.get() is None
    assert cache.source == "none"
    cache2 = P.PresenceCache(Source(b"{not json"), ttl_s=300, fallback=Source(OSError("gone")))
    assert cache2.get() is None


@pytest.mark.parametrize("data", [b"[]", b"\xff", b"{}"])
def test_parse_refuses(data: bytes) -> None:
    with pytest.raises(ConfigError):
        P.parse(data)

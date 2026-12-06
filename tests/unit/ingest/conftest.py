"""Collect tests run without network (06-collect-dates.md 9.3): any socket connect fails."""

from __future__ import annotations

import socket
import sys
from typing import Any

import pytest

if sys.version_info < (3, 12):  # ingest/ is Python 3.12 code; `make test-py39` checks rqa_common
    collect_ignore_glob = ["test_*.py"]


class NetworkBlocked(RuntimeError):
    pass


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: Any, **kwargs: Any) -> None:
        raise NetworkBlocked("network call in a unit test: " + repr(args[:2]))

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


@pytest.fixture
def deps(monkeypatch: pytest.MonkeyPatch, repo_root: Any) -> Any:
    """Collect handler dependencies on moto + the fake site (tests/unit/ingest/flow.py)."""
    pytest.importorskip("moto")
    from tests.unit.ingest.flow import make_deps

    with make_deps(monkeypatch, repo_root) as d:
        yield d

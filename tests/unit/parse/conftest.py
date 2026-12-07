"""Parse tests (07-parse-ingest-kb.md 19.2): no network, no AWS (moto only), synthetic fixtures."""

from __future__ import annotations

import socket
import sys
from typing import Any

import pytest

# ruff targets 3.12 for ingest/, but `make test-py39` collects this folder under 3.9
if sys.version_info < (3, 12):  # noqa: UP036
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


@pytest.fixture(scope="session")
def rules() -> Any:
    from ingest.parse.rules import load_rules
    from tests.unit.helpers import REPO_ROOT

    return load_rules(REPO_ROOT / "config/clause_rules.yaml")

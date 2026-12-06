"""Helpers of web/api/tests (11-web.md 14): FastAPI TestClient over fake deps. No network, no
AWS: the Runtime is the P06 fixture replay or an httpx MockTransport, keys are made in memory.
(Not a conftest.py: infra/cdk/tests imports its own `conftest` module by name.)"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from rqa_common.config import thresholds
from rqa_web.auth import FakeKeys, TokenVerifier
from rqa_web.deps import WebDeps
from rqa_web.main import create_app
from rqa_web.services.aurora import FixtureClauseSql
from rqa_web.services.runtime import FakeRuntime, RuntimeClient

REPO_ROOT = Path(__file__).resolve().parents[3]
SSE_DIR = REPO_ROOT / "contracts" / "examples" / "sse"
SESSION = "3f1c2a4e-8b7d-4c1a-9e2f-123456789abc"
CVID = "MFDS/MFDS-GMP-REG/제12조의2@2024-08-01"
RUN = "collect-2026-12-06"


class GsiRegistry:
    """Registry stand-in with GetItem, a main-table query and the GSI2 query (no AWS)."""

    def __init__(self, items: list[dict[str, Any]] | None = None) -> None:
        self.items = {(i["PK"], i["SK"]): copy.deepcopy(i) for i in items or []}
        self.gets = 0

    def get(self, pk: str, sk: str) -> dict[str, Any] | None:
        self.gets += 1
        item = self.items.get((pk, sk))
        return copy.deepcopy(item) if item else None

    def query(
        self, pk: str, sk_prefix: str | None = None, *, index: str | None = None
    ) -> list[dict[str, Any]]:
        if index is None:  # main table: PK = pk and begins_with(SK, sk_prefix)
            return [
                copy.deepcopy(i)
                for (p, sk), i in sorted(self.items.items())
                if p == pk and sk.startswith(sk_prefix or "")
            ]
        assert index == "GSI2"
        return [copy.deepcopy(i) for i in self.items.values() if i.get("res_run_id") == pk]

    def transact(self, ops: list[dict[str, Any]]) -> None:  # pragma: no cover - not used
        raise NotImplementedError


def res_item(site: str, run: str = RUN, **kw: Any) -> dict[str, Any]:
    item: dict[str, Any] = {
        "PK": "DOC#FDA#" + site,
        "SK": "RES#" + run + "#" + site,
        "site_code": site,
        "url": "https://example.org/" + site,
        "kind": "regulation",
        "row_status": "BLOCKED",
        "reason": "manual_required",
        "check_codes": [],
        "linked_sk": "",
        "res_run_id": run,
    }
    item.update(kw)
    return item


class Env:
    """One app with fake parts; `client(groups)` gives a TestClient with a token header."""

    def __init__(
        self,
        *,
        runtime: RuntimeClient | None = None,
        registry: GsiRegistry | None = None,
        limits: dict[str, Any] | None = None,
        sql: Any = None,
    ) -> None:
        self.keys = FakeKeys()
        self.runtime = runtime or FakeRuntime(SSE_DIR)
        self.registry = registry or GsiRegistry()
        self.sql = sql if sql is not None else FixtureClauseSql()
        merged: dict[str, Any] = dict(thresholds())
        merged.update(limits or {})
        verifier = TokenVerifier(
            issuer=self.keys.issuer, client_id=self.keys.client_id, keys=self.keys
        )
        self.deps = WebDeps(
            verifier=lambda: verifier,
            runtime=lambda: self.runtime,
            registry=lambda: self.registry,
            sql=lambda: self.sql,
            limits=merged,  # type: ignore[arg-type]
            fake_keys=self.keys,
            git_sha="abc1234",
        )
        self.app = create_app(environ={}, deps=self.deps)

    def token(self, sub: str = "user-1", groups: tuple[str, ...] = ("user",), **kw: Any) -> str:
        return self.keys.issue(sub, groups, **kw)

    def client(self, sub: str = "user-1", groups: tuple[str, ...] = ("user",)) -> TestClient:
        c = TestClient(self.app)
        c.headers["X-Auth-Token"] = self.token(sub, groups)
        return c

    def anonymous(self) -> TestClient:
        return TestClient(self.app)


def frames(text: str) -> list[str]:
    """SSE text -> blocks (`: ping` included) in order."""
    return [b for b in text.split("\n\n") if b.strip()]


def event_types(text: str) -> list[str]:
    out = []
    for block in frames(text):
        if block.startswith(":"):
            out.append("ping")
            continue
        for line in block.splitlines():
            if line.startswith("event: "):
                out.append(line[len("event: ") :])
    return out


class RecordingSql:
    """`Sql` stand-in: `answer(sql, params)` gives the rows of a query; writes are recorded."""

    def __init__(self, answer: Any = None, rowcount: int = 1) -> None:
        self.answer = answer or (lambda sql, params: [])
        self.rowcount = rowcount
        self.queries: list[tuple[str, dict[str, Any]]] = []
        self.writes: list[tuple[str, dict[str, Any]]] = []

    def query(self, sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        self.queries.append((sql, dict(params or {})))
        return [dict(r) for r in self.answer(sql, dict(params or {}))]

    def execute(self, sql: str, params: dict[str, Any] | None = None) -> int:
        self.writes.append((sql, dict(params or {})))
        return self.rowcount

    def batch(self, sql: str, param_sets: Any, chunk: int = 500) -> int:  # pragma: no cover
        raise AssertionError("the web API never writes in batches")

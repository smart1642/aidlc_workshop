"""App shape (11-web.md 1 · 3): `/api` prefix, docs paths, health, error body shape for unknown
routes, methods and unexpected exceptions; the error table of 05-contracts.md 7.3."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from web_helpers import Env

from rqa_common.enums import ErrorCode
from rqa_common.errors import ConfigError, InvalidError, NotFoundError, UnavailableError
from rqa_web.errors import (
    HTTP_STATUS,
    MESSAGES,
    WebError,
    from_rqa,
    internal_event,
    runtime_error_event,
)


def test_health_needs_nothing_and_reports_the_git_sha() -> None:
    r = Env().anonymous().get("/api/health")
    assert r.json() == {"ok": True, "version": "abc1234"}


PHASE1 = {
    "/api/health",
    "/api/auth/me",
    "/api/chat",
    "/api/chat/{session_id}/stop",
    "/api/clauses",
    "/api/collect/results.csv",
}
# 05-contracts.md 9.2 (Q15 and Q19). No /api/feedback (D-103), no PUT of models (R14, D-066).
PHASE2 = {
    "/api/documents",
    "/api/clauses/diff",
    "/api/revisions",
    "/api/reviews",
    "/api/reviews/{item_id}/decision",
    "/api/eval/runs",
    "/api/eval/runs/{run_id}",
    "/api/eval/compare",
    "/api/admin/models",
    "/api/admin/models/{node}",
    "/api/admin/sources",
    "/api/admin/sources/date-rules",
    "/api/admin/sources/{site_code}/date-rules/decision",
    "/api/collect/results",
}


def test_docs_paths_and_contract_routes() -> None:
    client = Env().anonymous()
    assert client.get("/api/docs").status_code == 200
    paths = set(client.get("/api/openapi.json").json()["paths"])
    assert paths >= PHASE1
    assert paths - PHASE1 == PHASE2  # Q15 · Q19 (05-contracts.md 9.2)
    assert client.get("/docs").status_code == 404


def test_unknown_route_method_and_crash_shapes() -> None:
    env = Env()
    client = env.anonymous()
    r = client.get("/api/nope")
    assert r.json() == {"error": {"code": "NOT_FOUND", "message": MESSAGES[ErrorCode.NOT_FOUND]}}
    assert client.get("/api/chat").status_code == 405

    def boom() -> object:
        raise RuntimeError("secret token value")

    env.deps.sql = boom  # type: ignore[assignment]
    crash = TestClient(env.app, raise_server_exceptions=False)
    crash.headers["X-Auth-Token"] = env.token()
    r = crash.get("/api/clauses", params={"ver": "MFDS/MFDS-GMP-REG/제1조@2020-01-01"})
    assert r.status_code == 500
    assert r.json()["error"]["detail"] == "internal"
    assert "secret" not in r.text


def test_http_status_table_covers_eight_codes() -> None:
    assert set(HTTP_STATUS) == set(ErrorCode) == set(MESSAGES)
    assert HTTP_STATUS[ErrorCode.FORBIDDEN] == 403
    assert HTTP_STATUS[ErrorCode.CONFIG_ERROR] == 500


@pytest.mark.parametrize(
    ("error", "status", "detail"),
    [
        (InvalidError("x", hint="question"), 400, "question"),
        (NotFoundError("x", hint="find_anchor"), 404, None),
        (ConfigError("x", hint="RQA_RUNTIME_ARN"), 500, "RQA_RUNTIME_ARN"),
        (UnavailableError("x"), 503, "internal"),
    ],
)
def test_from_rqa(error: Exception, status: int, detail: str | None) -> None:
    web = from_rqa(error)  # type: ignore[arg-type]
    assert web.status == status
    assert web.body()["error"].get("detail") == detail


def test_sse_error_events() -> None:
    assert runtime_error_event(None)["detail"] == "runtime_unavailable"
    assert runtime_error_event(404)["code"] == "INVALID"
    assert internal_event() == {
        "type": "error",
        "code": "UNAVAILABLE",
        "retryable": False,
        "message": MESSAGES[ErrorCode.UNAVAILABLE],
        "detail": "internal",
    }
    assert "BUDGET" not in {runtime_error_event(s)["code"] for s in (None, 400, 401, 429, 500)}
    assert WebError(ErrorCode.INVALID).body() == {
        "error": {"code": "INVALID", "message": MESSAGES[ErrorCode.INVALID]}
    }

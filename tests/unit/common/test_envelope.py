"""rqa_common.envelope: ok / err / wrap (05-contracts.md 7.1)."""

from __future__ import annotations

import io
import json

import pytest

from rqa_common import envelope, logging
from rqa_common.enums import ErrorCode
from rqa_common.errors import NotFoundError, ThrottledError

pytestmark = pytest.mark.py39


def test_ok_shape() -> None:
    env = envelope.ok({"items": [], "not_confirmed": True}, request_id="r1")
    assert env == {
        "schema_version": "1.0",
        "status": "ok",
        "request_id": "r1",
        "result": {"items": [], "not_confirmed": True},
        "error": None,
    }


def test_err_uses_retryable_table_and_hint() -> None:
    env = envelope.err(ErrorCode.THROTTLED, "slow down", request_id="r2", hint="back off")
    assert env["status"] == "error"
    assert env["error"] == {
        "code": "THROTTLED",
        "message": "slow down",
        "retryable": True,
        "hint": "back off",
    }
    no_hint = envelope.err("INVALID", "bad", request_id="r3", retryable=True)
    assert no_hint["error"] == {"code": "INVALID", "message": "bad", "retryable": True}


def test_err_rejects_unknown_code() -> None:
    with pytest.raises(ValueError, match="TIMEOUT"):
        envelope.err("TIMEOUT", "x", request_id="r")


def test_wrap_ok_binds_request_id_to_logs() -> None:
    seen = {}

    @envelope.wrap
    def tool(x: int) -> dict:
        seen.update(logging.current_context())
        return {"x": x}

    env = tool(3)
    assert env["status"] == "ok"
    assert env["result"] == {"x": 3}
    assert seen["request_id"] == env["request_id"]
    assert len(env["request_id"]) == 32
    assert tool(3)["request_id"] != env["request_id"]  # new id per call


def test_wrap_rqa_error_becomes_err(capsys: pytest.CaptureFixture[str]) -> None:
    @envelope.wrap
    def tool() -> None:
        raise NotFoundError("no such clause", hint="search_clauses로 먼저 찾을 것")

    env = tool()
    assert env["error"] == {
        "code": "NOT_FOUND",
        "message": "no such clause",
        "retryable": False,
        "hint": "search_clauses로 먼저 찾을 것",
    }
    line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert line["error_code"] == "NOT_FOUND"
    assert line["request_id"] == env["request_id"]


def test_wrap_other_exception_hides_message(capsys: pytest.CaptureFixture[str]) -> None:
    @envelope.wrap
    def tool() -> None:
        raise RuntimeError("database password is hunter2")

    env = tool()
    assert env["error"]["code"] == "UNAVAILABLE"
    assert env["error"]["retryable"] is True
    assert "hunter2" not in json.dumps(env)
    out = capsys.readouterr().out
    assert "RuntimeError" in out  # the raw text goes to the log only


def test_wrap_keeps_caller_query_id() -> None:
    stream = io.StringIO()
    log = logging.RqaLogger("tool.search", stream=stream)

    @envelope.wrap
    def tool() -> str:
        log.event("tool_call")
        raise ThrottledError("busy")

    with logging.log_context(query_id="q-1", trace_id=None):
        env = tool()
    line = json.loads(stream.getvalue())
    assert line["query_id"] == "q-1"
    assert "trace_id" not in line
    assert line["request_id"] == env["request_id"]
    assert env["error"]["retryable"] is True

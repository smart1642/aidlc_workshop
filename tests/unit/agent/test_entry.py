"""Entry points: request parsing, the user from the token, the Runtime handler, the CLI, the
query log row, and no model identifiers in agent / tools code."""

from __future__ import annotations

import base64
import io
import json
import re
from pathlib import Path
from typing import Any

import jsonschema
import pytest

from agent import app as app_mod
from agent import cli, query_log
from agent.auth import user_sub
from agent.events import parse
from agent.flow import run
from agent.service import model_cfg, parse_request, stream
from rqa_common.errors import ForbiddenError, InvalidError
from rqa_common.models import StaticModels
from tests.unit.agent.conftest import CV_NEW, QUERY_ID, SESSION_ID, fixed_wiring, make_request
from tests.unit.helpers import REPO_ROOT

BODY = {
    "question": "제12조의2에 따른 중대한 일탈 보고 기준은?",
    "session_id": SESSION_ID,
    "query_id": QUERY_ID,
}
COMPOSE = json.loads((REPO_ROOT / "contracts" / "compose_output.schema.json").read_text("utf-8"))
SSE = json.loads((REPO_ROOT / "contracts" / "sse_events.schema.json").read_text("utf-8"))


def _token(claims: dict[str, Any]) -> str:
    def part(d: dict[str, Any]) -> str:
        return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")

    return part({"alg": "none"}) + "." + part(claims) + ".sig"


# --- parse_request ------------------------------------------------------------------------------


def test_parse_request_ok_and_defaults() -> None:
    r = parse_request({**BODY, "question": "  질문  ", "as_of": "2022-01-01"}, "sub-1", "t")
    assert (r.question, r.kb, r.as_of, r.user_sub, r.trace_id) == (
        "질문",
        "main",
        "2022-01-01",
        "sub-1",
        "t",
    )


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"question": ""}, "question"),
        ({"question": "x" * 2001}, "question"),
        ({"question": 3}, "question"),
        ({"session_id": "nope"}, "session_id"),
        ({"query_id": None}, "query_id"),
        ({"as_of": "2022/01/01"}, "as_of"),
        ({"kb": "compare"}, "kb"),
    ],
)
def test_parse_request_names_the_bad_field(change: dict[str, Any], field: str) -> None:
    with pytest.raises(InvalidError) as e:
        parse_request({**BODY, **change}, "sub-1")
    assert e.value.hint == field


def test_parse_request_needs_a_user() -> None:
    with pytest.raises(InvalidError):
        parse_request(BODY, "")


# --- auth ---------------------------------------------------------------------------------------


def test_user_sub_from_the_bearer_token() -> None:
    assert user_sub({"authorization": "Bearer " + _token({"sub": "abc"})}) == "abc"
    assert user_sub({"Authorization": "bearer " + _token({"sub": "x", "user_sub": "y"})}) == "x"


@pytest.mark.parametrize(
    "headers",
    [
        None,
        {},
        {"Authorization": "Basic abc"},
        {"Authorization": "Bearer not-a-jwt"},
        {"Authorization": "Bearer a.!!!.c"},
        {"Authorization": "Bearer " + _token({"sub": ""})},
        {"Authorization": "Bearer a." + base64.urlsafe_b64encode(b"[1]").decode() + ".c"},
    ],
)
def test_user_sub_refuses(headers: Any) -> None:
    with pytest.raises(ForbiddenError):
        user_sub(headers)


# --- app.handle ---------------------------------------------------------------------------------


@pytest.fixture
def fake_app(monkeypatch: pytest.MonkeyPatch) -> Any:
    wiring, sql, _ = fixed_wiring()
    monkeypatch.setattr(app_mod, "wiring", lambda: wiring)
    return sql


def test_handle_streams_frames(fake_app: Any) -> None:
    headers = {"Authorization": "Bearer " + _token({"sub": "user-9"})}
    events = parse("".join(app_mod.handle(BODY, headers, "trace-9")))
    assert events[0] == {"type": "stage", "node": "query", "status": "start"}
    assert events[-1]["type"] == "final"
    assert fake_app.inserted[0]["user_sub"] == "user-9"
    assert fake_app.inserted[0]["trace_id"] == "trace-9"


def test_handle_bad_body_and_no_user(fake_app: Any) -> None:
    good = {"Authorization": "Bearer " + _token({"sub": "u"})}
    bad = parse("".join(app_mod.handle({**BODY, "kb": "compare"}, good)))
    assert bad == [
        {
            "type": "error",
            "code": "INVALID",
            "retryable": False,
            "message": bad[0]["message"],
            "detail": "kb",
        }
    ]
    assert parse("".join(app_mod.handle("[]", good)))[0]["detail"] == "body"
    assert parse("".join(app_mod.handle(BODY, {})))[0]["code"] == "FORBIDDEN"
    assert fake_app.inserted == []


def test_wiring_profile_fake(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RQA_RUNTIME_PROFILE", "fake")
    app_mod.wiring.cache_clear()
    try:
        assert app_mod.wiring().log_sql is not None
    finally:
        app_mod.wiring.cache_clear()


def test_stream_yields_in_order() -> None:
    wiring, _, _ = fixed_wiring()
    events = list(stream(make_request(BODY["question"]), wiring))
    assert events[0]["type"] == "stage"
    assert events[-1]["type"] == "final"


# --- CLI ----------------------------------------------------------------------------------------


def _cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = cli.main(list(argv), out, err)
    return code, out.getvalue(), err.getvalue()


def test_cli_ask_fake_prints_a_contract_final() -> None:
    code, out, err = _cli("ask", BODY["question"], "--fake")
    assert code == 0
    final = json.loads(out)
    jsonschema.validate(final, SSE)
    body = {
        k: final[k]
        for k in (
            "question_type",
            "answer",
            "citations",
            "cannot_answer",
            "cannot_answer_reason",
            "prompt_version",
        )
    }
    jsonschema.validate(body, COMPOSE)
    assert final["citations"][0]["clause_ver_id"] == CV_NEW
    stages = [json.loads(x) for x in err.splitlines() if x.startswith('{"type"')]
    nodes = [(e["node"], e["status"]) for e in stages if e["type"] == "stage"]
    assert [n for n, s in nodes if s == "start"] == [
        "query",
        "router",
        "evaluate",
        "compose",
        "verify",
    ]


def test_cli_record_then_replay(tmp_path: Path) -> None:
    rec = tmp_path / "run.jsonl"
    code, out, _ = _cli("ask", BODY["question"], "--fake", "--record", str(rec))
    assert code == 0
    lines = [json.loads(x) for x in rec.read_text("utf-8").splitlines()]
    assert {x["port"] for x in lines} == {"llm", "sql", "kb"}
    code2, out2, _ = _cli("ask", BODY["question"], "--replay", str(rec))
    assert code2 == 0
    assert json.loads(out2)["answer"] == json.loads(out)["answer"]


def test_cli_replay_runs_out(tmp_path: Path) -> None:
    rec = tmp_path / "empty.jsonl"
    rec.write_text("", encoding="utf-8")
    code, out, _ = _cli("ask", BODY["question"], "--replay", str(rec))
    assert code == 1
    assert json.loads(out)["type"] == "error"


def test_cli_tool_and_bad_usage() -> None:
    code, out, _ = _cli(
        "tool", "get_clause", "--args", json.dumps({"clause_ver_id": CV_NEW}), "--fake"
    )
    assert code == 0
    assert json.loads(out)["result"]["clause"]["clause_ver_id"] == CV_NEW
    assert _cli("tool", "get_clause", "--args", "{", "--fake")[0] == 2
    assert _cli("tool", "get_clause", "--args", "{}", "--fake")[0] == 1
    code, _, err = _cli("ask", "", "--fake")
    assert code == 2
    assert json.loads(err)["hint"] == "question"


def test_cli_tool_flags_like_the_p09_checklist() -> None:
    key = "MFDS/MFDS-GMP-REG/제12조의2"
    code, out, _ = _cli("tool", "revision_chain", "--clause-key", key, "--fake")
    assert code == 0
    assert len(json.loads(out)["result"]["steps"]) == 2
    code, out, _ = _cli(
        "tool", "search_clauses", "--query", "zzzz 없는 말", "--top-k", "3", "--fake"
    )
    assert code == 0
    assert json.loads(out)["result"]["items"] == []
    assert _cli("tool", "search_clauses", "--args", "[1]", "--fake")[0] == 2


def test_cli_out_of_scope_exit_code_zero() -> None:
    code, out, _ = _cli("ask", "오늘 날씨 어때?", "--fake")
    assert code == 0
    assert json.loads(out)["cannot_answer_reason"] == "out_of_scope"


# --- query_log ----------------------------------------------------------------------------------


def _state(question: str = BODY["question"]) -> Any:
    wiring, _, _ = fixed_wiring()
    return run(make_request(question), wiring.deps, lambda e: None)


def test_query_log_row_fields() -> None:
    state = _state()
    row = query_log.row(state, {"compose": {}})
    assert row["id"] == QUERY_ID
    assert row["q_type"] == "clause_search"
    assert row["cannot_answer"] is False
    assert row["tools"]["calls"][0]["tool"] == "search_clauses"
    assert row["intent"]["as_of_source"] == "default"
    assert set(re.findall(r":(\w+)", query_log.INSERT_SQL)) == set(row)
    assert "Authorization" not in json.dumps(row, ensure_ascii=False)


def test_query_log_row_for_abort_and_error() -> None:
    state = _state()
    state.end_event = {"type": "abort", "reason": "time_limit"}
    row = query_log.row(state, {})
    assert row["abort_reason"] == "time_limit"
    assert row["cannot_answer"] is None
    state.end_event = {"type": "error", "code": "UNAVAILABLE"}
    assert query_log.row(state, {})["tools"]["calls"][-1]["error_code"] == "UNAVAILABLE"


def test_query_log_write_never_raises() -> None:
    class Down:
        def execute(self, sql: str, params: Any = None) -> int:
            raise RuntimeError("down")

    state = _state()
    assert query_log.write(None, state, {}) is False
    assert query_log.write(Down(), state, {}) is False  # type: ignore[arg-type]


def test_model_cfg_has_prompt_versions() -> None:
    cfg = model_cfg(StaticModels())
    assert cfg["compose"]["prompt_version"] == "compose@1"
    assert "model_id" in cfg["router"]


# --- no model identifiers in code (14 4.7) --------------------------------------------------------


def test_no_model_ids_in_agent_or_tools_code() -> None:
    pattern = re.compile(r"anthropic\.|claude-|amazon\.nova|cohere\.|meta\.llama")
    hits = [
        str(p.relative_to(REPO_ROOT))
        for folder in ("agent", "tools")
        for p in (REPO_ROOT / folder).rglob("*.py")
        if pattern.search(p.read_text(encoding="utf-8"))
    ]
    assert hits == []

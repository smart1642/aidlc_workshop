"""`POST /api/chat` and `/stop` (11-web.md 3 · 4 · 14): SSE order, the five P06 fixtures, ping,
401 / 403, request checks, `X-Query-Id`, Runtime errors of the 7.3 table, session header."""

from __future__ import annotations

import asyncio
import hashlib
import json
import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from web_helpers import SESSION, SSE_DIR, Env, event_types, frames

from rqa_web.errors import runtime_error_event
from rqa_web.services.runtime import (
    SESSION_HEADER,
    FakeRuntime,
    HttpRuntime,
    RuntimeHttpError,
    Timeouts,
    fixture_name,
    runtime_url,
    session_header,
)
from rqa_web.services.sse import PING, relay

BODY = {"question": "일탈 보고 기한은?", "session_id": SESSION}


def post(env: Env, body: Any = None, **kw: Any) -> httpx.Response:
    return env.client(**kw).post("/api/chat", json=BODY if body is None else body)


def test_order_ping_first_then_runtime_frames_and_query_id() -> None:
    env = Env()
    r = post(env)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    assert r.headers["cache-control"] == "no-cache"
    assert r.headers["x-accel-buffering"] == "no"
    query_id = r.headers["x-query-id"]
    assert uuid.UUID(query_id).version == 4
    kinds = event_types(r.text)
    assert kinds[:3] == ["ping", "stage", "meta"]
    assert kinds[-1] == "final"
    assert r.text.startswith(": ping\n\n")
    first_stage = json.loads(frames(r.text)[1].split("data: ", 1)[1])
    assert (first_stage["node"], first_stage["status"]) == ("query", "start")
    meta = json.loads(frames(r.text)[2].split("data: ", 1)[1])
    assert meta["query_id"] == query_id
    sent = env.runtime.calls[0]  # type: ignore[attr-defined]
    assert sent["body"] == {**BODY, "query_id": query_id}
    assert sent["session"] == session_header("user-1", SESSION)


@pytest.mark.parametrize(
    ("question", "end"),
    [
        ("일탈 보고", "final"),
        ("out_of_scope 날씨", "final"),
        ("no_evidence 질문", "final"),
        ("abort 질문", "abort"),
        ("error 질문", "error"),
    ],
)
def test_five_fixtures_are_relayed_byte_for_byte(question: str, end: str) -> None:
    env = Env()
    r = post(env, {"question": question, "session_id": SESSION})
    body = r.text
    assert body.startswith(": ping\n\n")
    fixture = (SSE_DIR / fixture_name(question)).read_text(encoding="utf-8")
    fixture = fixture.replace("22222222-2222-4222-8222-222222222222", r.headers["x-query-id"])
    relayed = body[len(": ping\n\n") :]
    assert relayed.strip() == fixture.strip()
    assert event_types(body)[-1] == end


def test_ping_when_the_runtime_is_quiet() -> None:
    env = Env(runtime=FakeRuntime(SSE_DIR, delay_s=0.15), limits={"web.ping_interval_s": 0.05})
    kinds = event_types(post(env).text)
    assert kinds[0] == "ping"
    assert kinds.count("ping") >= 3
    assert kinds[-1] == "final"
    assert "ping" not in kinds[kinds.index("final") :]


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"question": "   ", "session_id": SESSION}, "question"),
        ({"question": "가" * 2001, "session_id": SESSION}, "question"),
        ({"question": "q", "session_id": "not-a-uuid"}, "session_id"),
        ({"question": "q", "session_id": SESSION[:-1]}, "session_id"),
        ({"question": "q", "session_id": SESSION, "as_of": "2024-02-30"}, "as_of"),
        ({"question": "q", "session_id": SESSION, "as_of": "20240201"}, "as_of"),
        ({"question": "q", "session_id": SESSION, "kb": "compare"}, "kb"),
        ({"session_id": SESSION}, "question"),
        ([1, 2], "body"),
    ],
)
def test_request_checks_are_400_invalid_with_query_id(body: Any, field: str) -> None:
    env = Env()
    r = post(env, body)
    assert r.status_code == 400
    assert r.json() == {
        "error": {"code": "INVALID", "message": "요청 형식이 올바르지 않아요.", "detail": field}
    }
    assert uuid.UUID(r.headers["x-query-id"])
    assert env.runtime.calls == []  # type: ignore[attr-defined]


def test_boundaries_accepted() -> None:
    env = Env()
    upper = SESSION.upper()
    ok = [
        {"question": " " + "가" * 2000 + " ", "session_id": upper},
        {"question": "q", "session_id": SESSION, "as_of": "2999-01-01", "kb": "main"},
    ]
    for body in ok:
        assert post(env, body).status_code == 200
    assert env.runtime.calls[1]["body"]["as_of"] == "2999-01-01"  # type: ignore[attr-defined]


def test_not_json_and_too_big_bodies() -> None:
    env = Env()
    c = env.client()
    r = c.post("/api/chat", content=b"{nope", headers={"Content-Type": "application/json"})
    assert (r.status_code, r.json()["error"]["detail"]) == (400, "body")
    r = c.post("/api/chat", json={"question": "q" * 20000, "session_id": SESSION})
    assert (r.status_code, r.json()["error"]["detail"]) == (400, "body")


def test_401_without_or_with_a_bad_token_and_no_query_id() -> None:
    env = Env()
    r = env.anonymous().post("/api/chat", json=BODY)
    assert r.status_code == 401
    assert r.json()["error"] == {
        "code": "FORBIDDEN",
        "message": "로그인이 필요해요.",
        "detail": "unauthorized",
    }
    assert "x-query-id" not in r.headers
    bad = env.anonymous().post("/api/chat", json=BODY, headers={"X-Auth-Token": "a.b.c"})
    assert bad.status_code == 401


def test_runtime_config_missing_is_500_config_error() -> None:
    from rqa_common.errors import ConfigError

    env = Env()

    def missing() -> Any:
        raise ConfigError("missing RQA_RUNTIME_ARN", hint="RQA_RUNTIME_ARN")

    env.deps.runtime = missing
    r = post(env)
    assert r.status_code == 500
    assert r.json()["error"]["code"] == "CONFIG_ERROR"
    assert r.json()["error"]["detail"] == "RQA_RUNTIME_ARN"
    assert r.headers["x-query-id"]


def _mock(status: int, body: bytes = b"") -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, content=body)

    return httpx.MockTransport(handler)


@pytest.mark.parametrize(
    ("status", "code", "retryable", "detail"),
    [
        (500, "UNAVAILABLE", True, "runtime_unavailable"),
        (503, "UNAVAILABLE", True, "runtime_unavailable"),
        (401, "FORBIDDEN", False, "runtime_rejected"),
        (403, "FORBIDDEN", False, "runtime_rejected"),
        (400, "INVALID", False, "runtime_invalid"),
        (429, "THROTTLED", True, "runtime_throttled"),
    ],
)
def test_runtime_http_errors_become_one_sse_error(
    status: int, code: str, retryable: bool, detail: str
) -> None:
    runtime = HttpRuntime(
        region="ap-northeast-2",
        runtime_arn="arn:aws:bedrock-agentcore:ap-northeast-2:111111111111:runtime/rqa_qa_runtime-x",
        transport=_mock(status, b"no"),
    )
    env = Env(runtime=runtime)
    r = post(env)
    assert event_types(r.text) == ["ping", "error"]
    error = json.loads(frames(r.text)[1].split("data: ", 1)[1])
    assert error == {**runtime_error_event(status), "type": "error"}
    assert (error["code"], error["retryable"], error["detail"]) == (code, retryable, detail)


def test_runtime_connection_failure_is_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    runtime = HttpRuntime(
        region="ap-northeast-2", runtime_arn="arn:x", transport=httpx.MockTransport(handler)
    )
    r = post(Env(runtime=runtime))
    error = json.loads(frames(r.text)[1].split("data: ", 1)[1])
    assert (error["code"], error["detail"], error["retryable"]) == (
        "UNAVAILABLE",
        "runtime_unavailable",
        True,
    )


def test_http_runtime_sends_bearer_session_and_streams_chunks() -> None:
    seen: dict[str, Any] = {}
    payload = (SSE_DIR / "ok.txt").read_bytes()

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["headers"] = dict(request.headers)
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, content=payload)

    arn = "arn:aws:bedrock-agentcore:ap-northeast-2:111111111111:runtime/rqa_qa_runtime-x"
    runtime = HttpRuntime(
        region="ap-northeast-2", runtime_arn=arn, transport=httpx.MockTransport(handler)
    )
    env = Env(runtime=runtime)
    r = post(env)
    assert event_types(r.text)[-1] == "final"
    assert seen["url"] == runtime_url("ap-northeast-2", arn)
    assert "%3A" in seen["url"]
    assert "%2F" in seen["url"]
    assert seen["headers"]["authorization"].startswith("Bearer ey")
    assert seen["headers"][SESSION_HEADER.lower()] == session_header("user-1", SESSION)
    assert seen["headers"]["accept"] == "text/event-stream"
    assert seen["body"]["query_id"] == r.headers["x-query-id"]


def test_session_header_differs_per_sub_and_is_sha256() -> None:
    a = session_header("sub-a", SESSION)
    b = session_header("sub-b", SESSION)
    assert a != b
    assert a == hashlib.sha256(("sub-a:" + SESSION).encode()).hexdigest()
    assert len(a) == 64


def test_stop_uses_the_callers_own_session_and_is_idempotent() -> None:
    env = Env()
    for sub in ("sub-a", "sub-b", "sub-a"):
        r = env.client(sub=sub).post("/api/chat/" + SESSION + "/stop", json={})
        assert (r.status_code, r.json()) == (200, {"stopped": True})
    stopped = env.runtime.stopped  # type: ignore[attr-defined]
    assert stopped == [
        session_header("sub-a", SESSION),
        session_header("sub-b", SESSION),
        session_header("sub-a", SESSION),
    ]


def test_stop_checks_and_runtime_answers() -> None:
    env = Env()
    assert env.client().post("/api/chat/nope/stop", json={}).status_code == 400
    assert env.anonymous().post("/api/chat/" + SESSION + "/stop", json={}).status_code == 401

    def runtime(status: int) -> HttpRuntime:
        return HttpRuntime(region="ap-northeast-2", runtime_arn="arn:x", transport=_mock(status))

    for status, expected in ((404, 200), (204, 200), (403, 403), (500, 503), (429, 503)):
        r = Env(runtime=runtime(status)).client().post("/api/chat/" + SESSION + "/stop", json={})
        assert r.status_code == expected, status


def test_stop_connection_failure() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    runtime = HttpRuntime(
        region="ap-northeast-2", runtime_arn="arn:x", transport=httpx.MockTransport(handler)
    )
    r = Env(runtime=runtime).client().post("/api/chat/" + SESSION + "/stop", json={})
    assert r.status_code == 503
    assert r.json()["error"]["detail"] == "runtime_unavailable"


# --- relay unit checks (asyncio, no HTTP) --------------------------------------------------------


async def _collect(stream: AsyncIterator[bytes]) -> list[bytes]:
    return [chunk async for chunk in stream]


async def _chunks(*parts: bytes) -> AsyncIterator[bytes]:
    for part in parts:
        yield part


def test_relay_joins_split_frames_and_utf8() -> None:
    text = 'event: stage\ndata: {"type":"stage","node":"query","status":"start"}\n\n'
    raw = (
        "event: final\ndata: "
        + json.dumps({"type": "final", "answer": "답"}, ensure_ascii=False)
        + "\n\n"
    ).encode()
    cut = raw.index("답".encode()) + 1  # middle of a UTF-8 character
    out = asyncio.run(
        _collect(
            relay(
                _chunks(text.encode()[:7], text.encode()[7:], raw[:cut], raw[cut:]),
                ping_interval_s=10,
                total_s=10,
            )
        )
    )
    assert out[0] == PING
    joined = b"".join(out[1:]).decode("utf-8")
    assert joined == text + raw.decode()
    assert all(chunk.endswith(b"\n\n") for chunk in out)


def test_relay_unknown_event_and_trailing_frame_without_blank_line() -> None:
    out = asyncio.run(
        _collect(
            relay(
                _chunks(b'event: future\ndata: {"type":"future"}'), ping_interval_s=10, total_s=10
            )
        )
    )
    assert out == [PING, b'event: future\ndata: {"type":"future"}\n\n']


def test_relay_total_time_limit_gives_unavailable() -> None:
    async def slow() -> AsyncIterator[bytes]:
        await asyncio.sleep(1)
        yield b"never\n\n"

    out = asyncio.run(_collect(relay(slow(), ping_interval_s=0.02, total_s=0.07)))
    assert out[0] == PING
    last = json.loads(out[-1].decode().split("data: ", 1)[1])
    assert (last["code"], last["detail"]) == ("UNAVAILABLE", "runtime_unavailable")
    assert b"never" not in b"".join(out)


def test_relay_internal_failure_is_internal_error() -> None:
    async def broken() -> AsyncIterator[bytes]:
        yield b'event: stage\ndata: {"type":"stage"}\n\n'
        raise ValueError("boom")

    out = asyncio.run(_collect(relay(broken(), ping_interval_s=10, total_s=10)))
    last = json.loads(out[-1].decode().split("data: ", 1)[1])
    assert (last["code"], last["retryable"], last["detail"]) == ("UNAVAILABLE", False, "internal")
    assert "boom" not in out[-1].decode()


def test_relay_runtime_error_mid_stream() -> None:
    async def failing() -> AsyncIterator[bytes]:
        yield b'event: stage\ndata: {"type":"stage"}\n\n'
        raise RuntimeHttpError(None)

    out = asyncio.run(_collect(relay(failing(), ping_interval_s=10, total_s=10)))
    assert json.loads(out[-1].decode().split("data: ", 1)[1])["detail"] == "runtime_unavailable"


def test_fake_runtime_picks_fixture_and_timeouts_default() -> None:
    assert fixture_name("ABORT now") == "abort.txt"
    assert fixture_name("hello") == "ok.txt"
    assert Timeouts() == Timeouts(connect_s=5.0, read_s=75.0, total_s=100.0)

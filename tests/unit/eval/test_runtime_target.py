"""`run_qa --target runtime` (12-eval.md 9.3, EV-11, D-166): the M2M token (client credentials,
cache, errors), the SSE reader, the Runtime call (headers, end event, failures) and a whole fake
run whose answers come through an httpx mock that plays the Runtime with the in-process agent.
No AWS, no network."""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

import httpx

from eval import run_qa
from eval import runtime_target as RT
from eval.sources import FixtureSource
from rqa_common.errors import ConfigError, UnavailableError
from tests.unit.eval.test_run_qa import FIX, RUN_A, RUN_B, _run, ws  # noqa: F401 - fixture

DOMAIN = "rqa-dev-1111.auth.ap-northeast-2.amazoncognito.com"
ARN = "arn:aws:bedrock-agentcore:ap-northeast-2:111111111111:runtime/rqa_qa_runtime-abc"
SECRET = json.dumps({"client_id": "ci-client", "client_secret": "fake-secret", "scope": "rqa/x"})


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def _token_handler(calls: list[httpx.Request], status: int = 200, body: Any = None) -> Any:
    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        payload = {"access_token": "tok-" + str(len(calls)), "expires_in": 3600}
        return httpx.Response(status, json=payload if body is None else body)

    return handle


def test_token_client_credentials_and_cache() -> None:
    calls: list[httpx.Request] = []
    clock = Clock()
    token = RT.M2MToken(
        domain=DOMAIN,
        secret_json=SECRET,
        transport=httpx.MockTransport(_token_handler(calls)),
        clock=clock,
    )
    assert token.get() == "tok-1"
    request = calls[0]
    assert str(request.url) == "https://" + DOMAIN + "/oauth2/token"
    assert parse_qs(request.content.decode()) == {
        "grant_type": ["client_credentials"],
        "scope": ["rqa/x"],
    }
    basic = base64.b64decode(request.headers["authorization"].split()[1]).decode()
    assert basic == "ci-client:fake-secret"
    clock.now = 3600 - RT.REFRESH_MARGIN_S - 1
    assert token.get() == "tok-1"  # cached
    clock.now = 3600 - RT.REFRESH_MARGIN_S
    assert token.get() == "tok-2"  # refreshed before it expires


@pytest.mark.parametrize(
    ("secret", "domain", "message"),
    [
        ("not json", DOMAIN, "not JSON"),
        (json.dumps({"client_id": "x"}), DOMAIN, "client_id and client_secret"),
        (json.dumps(["x"]), DOMAIN, "client_id and client_secret"),
        (SECRET, "", "RQA_COGNITO_DOMAIN"),
    ],
)
def test_token_bad_configuration(secret: str, domain: str, message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        RT.M2MToken(domain=domain, secret_json=secret)


@pytest.mark.parametrize(
    ("status", "body", "message"),
    [(400, {"error": "invalid_client"}, "status 400"), (200, {"x": 1}, "no access_token")],
)
def test_token_endpoint_failures(status: int, body: Any, message: str) -> None:
    calls: list[httpx.Request] = []
    token = RT.M2MToken(
        domain=DOMAIN,
        secret_json=SECRET,
        transport=httpx.MockTransport(_token_handler(calls, status, body)),
    )
    with pytest.raises(UnavailableError, match=message):
        token.get()


def test_token_connection_failure_hides_the_secret() -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    token = RT.M2MToken(domain=DOMAIN, secret_json=SECRET, transport=httpx.MockTransport(boom))
    with pytest.raises(UnavailableError) as info:
        token.get()
    assert "fake-secret" not in str(info.value)


def test_parse_sse_frames_and_comments() -> None:
    lines = [": ping", "", "event: stage", 'data: {"type":"stage"}', "", 'data: {"type":"final"}']
    assert list(RT.parse_sse(iter(lines))) == [{"type": "stage"}, {"type": "final"}]


# --- the Runtime call -------------------------------------------------------------------------


def _frames(events: list[dict[str, Any]]) -> bytes:
    return b"".join(
        (": ping\n\nevent: " + e["type"] + "\ndata: " + json.dumps(e) + "\n\n").encode()
        for e in events
    )


def _invoker(handler: Any) -> RT.RuntimeInvoker:
    def both(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth2/token":
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 3600})
        return handler(request)  # type: ignore[no-any-return]

    transport = httpx.MockTransport(both)
    token = RT.M2MToken(domain=DOMAIN, secret_json=SECRET, transport=transport)
    return RT.RuntimeInvoker(region="ap-northeast-2", runtime_arn=ARN, token=token,
                             transport=transport)  # fmt: skip


def test_invoke_sends_bearer_session_and_stops_at_the_end_event() -> None:
    seen: list[httpx.Request] = []
    events = [
        {"type": "stage", "node": "router", "status": "done", "tool_calls": 2},
        {"type": "final", "answer": "a", "citations": []},
        {"type": "stage", "node": "after"},
    ]

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=_frames(events))

    invoker = _invoker(handle)
    got = invoker.invoke({"question": "q", "session_id": "s-1", "query_id": "q-1"})
    assert [e["type"] for e in got] == ["stage", "final"]
    request = seen[0]
    assert request.url.host == "bedrock-agentcore.ap-northeast-2.amazonaws.com"
    assert request.url.raw_path.decode().endswith("/invocations")
    assert "arn%3Aaws%3Abedrock-agentcore" in request.url.raw_path.decode()
    assert request.headers["authorization"] == "Bearer tok"
    assert request.headers["accept"] == "text/event-stream"
    assert request.headers[RT.SESSION_HEADER] == invoker.session("s-1")
    assert len(invoker.session("s-1")) == 64
    assert invoker.session("s-1") != invoker.session("s-2")


@pytest.mark.parametrize(
    ("handler", "message"),
    [
        (lambda r: httpx.Response(403, text="no"), "runtime status 403"),
        (lambda r: httpx.Response(200, content=b"data: {broken\n\n"), "not JSON"),
    ],
)
def test_invoke_failures_are_unavailable(handler: Any, message: str) -> None:
    with pytest.raises(UnavailableError, match=message):
        _invoker(handler).invoke({"question": "q", "session_id": "s", "query_id": "q"})


def test_invoke_timeout_is_unavailable() -> None:
    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(UnavailableError, match="ReadTimeout"):
        _invoker(slow).invoke({"question": "q", "session_id": "s", "query_id": "q"})


def test_invoker_needs_region_and_arn() -> None:
    token = RT.M2MToken(domain=DOMAIN, secret_json=SECRET)
    with pytest.raises(ConfigError, match="RQA_RUNTIME_ARN"):
        RT.RuntimeInvoker(region="ap-northeast-2", runtime_arn="", token=token)


def test_runtime_parts_from_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(RT.SECRET_ENV, raising=False)
    with pytest.raises(ConfigError, match=RT.SECRET_ENV):
        RT.runtime_parts(lambda name: SECRET)
    monkeypatch.setenv(RT.SECRET_ENV, "rqa/ci-cognito")
    monkeypatch.setenv("RQA_COGNITO_DOMAIN", DOMAIN)
    monkeypatch.setenv("RQA_REGION", "ap-northeast-2")
    monkeypatch.setenv("RQA_RUNTIME_ARN", ARN)
    asked: list[str] = []

    def read(name: str) -> str:
        asked.append(name)
        return SECRET

    calls: list[httpx.Request] = []
    invoker = RT.runtime_parts(read, transport=httpx.MockTransport(_token_handler(calls)))
    assert asked == ["rqa/ci-cognito"]
    assert len(calls) == 1  # logged in before the first item
    assert invoker.url == RT.runtime_url("ap-northeast-2", ARN)


# --- a whole run: answers through the Runtime mock ------------------------------------------


class AgentRuntimeMock:
    """Plays the Runtime: runs the in-process agent (fake wiring) for each POST and streams its
    events as SSE, like agent/app.py."""

    def __init__(self, wiring: Any) -> None:
        self.wiring = wiring
        self.bodies: list[dict[str, Any]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        from agent.service import answer, parse_request

        if request.url.path == "/oauth2/token":
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 3600})
        body = json.loads(request.content)
        self.bodies.append(body)
        events: list[dict[str, Any]] = []
        answer(parse_request(body, "ci-client"), self.wiring, events.append)
        return httpx.Response(200, content=_frames(events))


def test_runtime_target_run_scores_like_local(ws: Path) -> None:  # noqa: F811
    from agent.wiring import fake_wiring

    wiring = fake_wiring()[0]
    mock = AgentRuntimeMock(fake_wiring()[0])
    transport = httpx.MockTransport(mock)
    token = RT.M2MToken(domain=DOMAIN, secret_json=SECRET, transport=transport)
    invoker = RT.RuntimeInvoker(
        region="ap-northeast-2", runtime_arn=ARN, token=token, transport=transport
    )
    cfg = run_qa.RunConfig(golden="qa.jsonl", split="all", target="runtime", run_id=RUN_A)
    source = FixtureSource(ws / "src")
    remote = run_qa.evaluate(cfg, RT.RuntimeAgent(wiring, invoker), source, root=ws)
    assert len(mock.bodies) == remote["metrics"]["n_items"] == 8
    assert all("as_of" not in b or b["as_of"] for b in mock.bodies)
    assert remote["run"]["summary"]["target"] == "runtime"
    first = remote["items"][0]["actual"]
    assert first["n_tool_calls"] is not None
    assert first["n_llm_calls"] is None
    local_cfg = run_qa.RunConfig(golden="qa.jsonl", split="all", run_id=RUN_B)
    local = run_qa.evaluate(local_cfg, run_qa.LocalAgent(fake_wiring()[0]), source, root=ws)
    for key in ("r5_hits", "gold_cited_rate", "refusal_recall", "false_refusal"):
        assert remote["metrics"][key] == local["metrics"][key], key


def test_runtime_answer_without_end_event_is_an_item_error(ws: Path) -> None:  # noqa: F811
    from agent.wiring import fake_wiring

    invoker = _invoker(lambda r: httpx.Response(200, content=_frames([{"type": "stage"}])))
    agent = RT.RuntimeAgent(fake_wiring()[0], invoker)
    out = agent.ask("질문", "2026-01-01")
    assert out["end"] == {"type": "error", "code": "stream_closed"}
    assert out["n_tool_calls"] is None


def test_cli_refuses_runtime_with_fake(ws: Path) -> None:  # noqa: F811
    code, _ = _run(ws, None, "--fake", "--target", "runtime")
    assert code == 2
    assert FIX.exists()

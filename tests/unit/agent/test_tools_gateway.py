"""agent/tools_gateway.py over the in-process MCP server of tools/mcp_server.py (Q13 AG-11): same
names and envelopes as the local tools, transport failures UNAVAILABLE, a refusal FORBIDDEN, and
`Wiring.for_token` giving each request tools that carry its own token."""

from __future__ import annotations

import json
from typing import Any

import pytest
from mcp import types

from agent import app
from agent.tools_gateway import GatewayTools, envelope_of
from agent.tools_local import LocalTools
from agent.wiring import Wiring, fake_wiring, local_deps
from rqa_common.errors import ConfigError, NotFoundError
from tests.unit.agent.conftest import CV_NEW, corpus_tools
from tools import mcp_server


@pytest.fixture
def pair() -> tuple[GatewayTools, LocalTools]:
    local = corpus_tools()[0]
    server = mcp_server.build_server(lambda: local.deps)
    return GatewayTools(lambda: server), local


def test_same_face_as_the_local_tools(pair: tuple[GatewayTools, LocalTools]) -> None:
    gw, local = pair
    assert gw.names() == local.names()
    assert gw.model_specs() == local.model_specs()


def test_calls_round_trip_over_mcp(pair: tuple[GatewayTools, LocalTools]) -> None:
    gw, local = pair
    args = {"query": "중대한 일탈 보고", "top_k": 3}
    over_mcp = gw.call("search_clauses", args)
    in_process = local.call("search_clauses", args)
    assert over_mcp["status"] == "ok"
    assert over_mcp["result"] == in_process["result"]
    assert gw.call_full("get_clause", {"clause_ver_id": CV_NEW})["status"] == "ok"
    assert gw.read(CV_NEW)["clause_ver_id"] == CV_NEW


def test_errors_keep_their_codes(pair: tuple[GatewayTools, LocalTools]) -> None:
    gw, _local = pair
    bad = gw.call("graph_neighbors", {"node_id": "Clause:X/Y/1@2024-01-01", "depth": 3})
    assert bad["error"]["code"] == "INVALID"
    unknown = gw.call("drop_everything", {})
    assert unknown["error"]["code"] == "INVALID"
    with pytest.raises(NotFoundError):
        gw.read("MFDS/NO-DOC/제1조@2020-01-01")


def test_transport_failure_is_unavailable() -> None:
    def broken() -> Any:
        raise OSError("connection refused")

    env = GatewayTools(broken).call("list_sources", {})
    assert env["error"]["code"] == "UNAVAILABLE"
    assert env["error"]["retryable"] is True


def test_envelope_of_results_without_structured_content() -> None:
    inner = {"status": "ok", "result": {"x": 1}, "request_id": "r"}
    text = types.TextContent(type="text", text=json.dumps(inner))
    assert envelope_of(types.CallToolResult(content=[text]))["result"] == {"x": 1}
    refused = types.CallToolResult(
        content=[types.TextContent(type="text", text="Tool call not allowed by policy")],
        is_error=True,
    )
    assert envelope_of(refused)["error"]["code"] == "FORBIDDEN"
    empty = types.CallToolResult(content=[])
    assert envelope_of(empty)["error"]["code"] == "UNAVAILABLE"


def test_for_token_swaps_the_tools_per_request() -> None:
    base, _sql, _kb = fake_wiring()
    assert base.for_token("t") is base  # no Gateway: the same wiring
    seen: list[str] = []

    def gateway(token: str) -> GatewayTools:
        seen.append(token)
        return GatewayTools(lambda: None)

    wired = Wiring(deps=base.deps, log_sql=None, gateway=gateway)
    one, two = wired.for_token("token-a"), wired.for_token("token-b")
    assert seen == ["token-a", "token-b"]
    assert one.deps.tools is not two.deps.tools
    assert wired.deps.tools is base.deps.tools  # the shared wiring is not changed
    with pytest.raises(ConfigError):
        local_deps(one.deps.tools)


def test_app_hands_the_bearer_token_to_the_wiring(monkeypatch: pytest.MonkeyPatch) -> None:
    tokens: list[str] = []
    base, _sql, _kb = fake_wiring()

    class Spy(Wiring):
        def for_token(self, token: str) -> Wiring:
            tokens.append(token)
            return base

    spy = Spy(deps=base.deps, log_sql=None)
    monkeypatch.setattr(app, "wiring", lambda: spy)
    header = "Bearer " + _token({"sub": "user-1"})
    frames = list(
        app.handle(
            {"question": "중대한 일탈 보고 기한은?", "session_id": SESSION, "query_id": QUERY},
            {"Authorization": header},
        )
    )
    assert tokens == [header.split(" ", 1)[1]]
    assert frames


SESSION = "11111111-1111-4111-8111-111111111111"
QUERY = "22222222-2222-4222-8222-222222222222"


def _token(claims: dict[str, Any]) -> str:
    import base64

    def part(value: dict[str, Any]) -> str:
        return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")

    return part({"alg": "none"}) + "." + part(claims) + ".sig"


def test_ag17_tools_field_records_calls_over_mcp() -> None:
    """Q18 AG-17 `tools` of app.query_log also covers calls that go through the Gateway path."""
    import dataclasses

    from agent.service import answer
    from tests.unit.agent.conftest import fixed_wiring, make_request

    wiring, sql, _kb = fixed_wiring()
    local = wiring.deps.tools
    assert isinstance(local, LocalTools)
    server = mcp_server.build_server(lambda: local.deps)
    deps = dataclasses.replace(wiring.deps, tools=GatewayTools(lambda: server))
    over_mcp = dataclasses.replace(wiring, deps=deps)
    answer(make_request("제12조의2에 따른 중대한 일탈 보고 기준은?"), over_mcp, lambda e: None)
    (row,) = sql.inserted
    calls = row["tools"]["calls"]
    assert calls
    assert all("tool_why" in c and "tool_result" in c for c in calls)
    assert any(c["status"] == "ok" and c["tool_result"]["rows"] for c in calls)

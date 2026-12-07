"""tools/gateway.py: a Gateway Lambda call -> one envelope (tool name from the client context,
foreign tools refused, claims read when present, the Cedar limits checked again)."""

from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest

from rqa_common.adapters.fake import FakeSql
from rqa_common.errors import InvalidError
from tests.unit.tools.rows import DOC
from tools import gateway as G
from tools import spec as tool_spec
from tools.common import ToolDeps


def _context(name: str | None, claims: Any = None) -> SimpleNamespace:
    custom: dict[str, Any] = {}
    if name is not None:
        custom[G.TOOL_NAME_KEY] = name
    if claims is not None:
        custom[G.CLAIMS_KEY] = claims
    return SimpleNamespace(client_context=SimpleNamespace(custom=custom))


def _deps(sql: FakeSql | None = None) -> ToolDeps:
    return ToolDeps(sql=sql or FakeSql(), today=lambda: date(2026, 12, 6))


def test_ok_call_through_the_search_target() -> None:
    sql = FakeSql().on_query("label = 'Regulation'", [])
    env = G.handle(
        "rqa-tools-search", {"agency": "MFDS"}, _context("rqa-tools-search___list_sources"),
        _deps(sql),
    )  # fmt: skip
    assert env["status"] == "ok"
    assert env["result"]["not_confirmed"] is True


def test_bare_tool_name_is_accepted() -> None:
    sql = FakeSql().on_query("label = 'RegulationVersion'", [])
    env = G.handle(
        "rqa-tools-search", {"doc_id": DOC}, _context("get_revision_history"), _deps(sql)
    )
    assert env["status"] == "ok"


@pytest.mark.parametrize(
    ("target", "event", "context"),
    [
        ("rqa-tools-search", {}, _context(None)),  # no tool name
        ("rqa-tools-search", {}, SimpleNamespace()),  # no client context at all
        ("rqa-tools-search", {"node_id": "x"}, _context("rqa-tools-graph___graph_neighbors")),
        ("rqa-tools-graph", {}, _context("rqa-tools-search___traverse")),  # wrong target prefix
        ("rqa-tools-graph", {}, _context("rqa-tools-graph___drop_table")),  # unknown tool
        ("rqa-tools-graph", ["not", "an", "object"], _context("describe_graph")),
    ],
)
def test_bad_requests_are_invalid_envelopes(target: str, event: Any, context: Any) -> None:
    env = G.handle(target, event, context, _deps())
    assert env["status"] == "error"
    assert env["error"]["code"] == "INVALID"


def test_limits_hold_whatever_the_claims() -> None:
    sql = FakeSql()
    env = G.handle(
        "rqa-tools-graph",
        {"node_id": "Clause:MFDS/X/1@2024-01-01", "depth": 3},
        _context("rqa-tools-graph___graph_neighbors", {"rqa_role": "admin"}),
        _deps(sql),
    )
    assert env["error"]["code"] == "INVALID"
    assert sql.calls == []


def test_request_of_reads_claims_as_object_or_json_text() -> None:
    name = "rqa-tools-graph___describe_graph"
    _, args, claims = G.request_of("rqa-tools-graph", None, _context(name, {"rqa_role": "user"}))
    assert args == {}
    assert claims == {"rqa_role": "user"}
    text = json.dumps({"client_id": "m2m"})
    assert G.request_of("rqa-tools-graph", {}, _context(name, text))[2] == {"client_id": "m2m"}
    assert G.request_of("rqa-tools-graph", {}, _context(name, "{broken"))[2] is None
    with pytest.raises(InvalidError):
        G.request_of("rqa-tools-graph", {}, _context(""))


def test_every_tool_has_exactly_one_target() -> None:
    served = [s.name for t in tool_spec.TARGETS for s in tool_spec.for_target(t)]
    assert sorted(served) == sorted(tool_spec.ALL_TOOLS)


def test_mcp_server_lists_gateway_names_in_file_order() -> None:
    import anyio
    from mcp import Client

    from tools import mcp_server

    server = mcp_server.build_server(_deps)

    async def names() -> list[str]:
        async with Client(server) as client:
            listed = await client.list_tools()
            return [t.name for t in listed.tools]

    assert anyio.run(names) == [s.gateway_name for s in tool_spec.specs().values()]

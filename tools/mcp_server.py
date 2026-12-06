"""The 10 tools as a local MCP server (Q13 AG-09 · AG-11, 09-retrieval-agent.md 3.5 · 10).

Same names and schemas as behind the Gateway: each tool is listed as `<target>___<tool>`
(tools/gateway_tools.json order, the description and input schema of `tools.spec`), so the
Runtime's MCP client (agent/tools_gateway.py) speaks to this server and to `rqa-gw` alike. A call
is `call_tool(for_llm=True)`: the envelope goes back as JSON text plus `structured_content`;
an error envelope sets `is_error`. No Cedar here: the limits of `check_limits` still apply.

    uv run python -m tools.mcp_server --dsn postgresql://postgres@localhost:5432/rqa  # local DB
    uv run python -m tools.mcp_server            # stdio, ports of the runtime profile (AWS)

With `--dsn` the tools read a local PostgreSQL (no KB: `search_clauses` answers UNAVAILABLE).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from mcp import types
from mcp.server import Server

from rqa_common.errors import InvalidError
from tools import spec as tool_spec
from tools.common import ToolDeps
from tools.run import call_tool

SERVER_NAME = "rqa-tools"


def tool_list() -> list[types.Tool]:
    return [
        types.Tool(
            name=s.gateway_name,
            description=s.description,
            input_schema=dict(s.input_schema),
        )
        for s in tool_spec.specs().values()
    ]


def call_result(envelope: dict[str, Any]) -> types.CallToolResult:
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=json.dumps(envelope, ensure_ascii=False))],
        structured_content=envelope,
        is_error=envelope.get("status") != "ok",
    )


def build_server(deps: Callable[[], ToolDeps]) -> Server[Any]:
    """An MCP server whose tools run on `deps()` (read per call: the ports may be lazy)."""

    async def list_tools(_ctx: Any, _params: Any) -> types.ListToolsResult:
        return types.ListToolsResult(tools=tool_list())

    async def call(_ctx: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
        try:
            _target, tool = tool_spec.split_gateway_name(params.name)
        except InvalidError:  # an unknown name: let call_tool give its INVALID envelope
            tool = params.name
        envelope = call_tool(tool, dict(params.arguments or {}), deps(), for_llm=True)
        return call_result(dict(envelope))

    return Server(SERVER_NAME, on_list_tools=list_tools, on_call_tool=call)


def main(argv: list[str] | None = None) -> None:  # pragma: no cover - a stdio process
    import argparse

    import anyio
    from mcp.server.stdio import stdio_server

    parser = argparse.ArgumentParser(prog="tools.mcp_server")
    parser.add_argument("--dsn", help="local PostgreSQL (rqa_common.adapters.pg_local)")
    args = parser.parse_args(argv)
    if args.dsn:
        from rqa_common.adapters.pg_local import PgSql

        local = ToolDeps(sql=PgSql(args.dsn))
        server = build_server(lambda: local)
    else:
        from tools.gateway import deps_from_env

        server = build_server(deps_from_env)

    async def serve() -> None:
        async with stdio_server() as (read, write):
            await server.run(read, write, server.create_initialization_options())

    anyio.run(serve)


if __name__ == "__main__":  # pragma: no cover
    main()

"""The tools behind the Gateway as an MCP client (Q13 AG-11, 09-retrieval-agent.md 10).

`GatewayTools` has the face of `LocalTools` (bare names, the same model specs from
tools/gateway_tools.json, envelopes back) but each call goes over MCP to `rqa-gw` with the
caller's own access token (`Authorization: Bearer`, GR-33: the token is never made or widened
here). The Gateway names a tool `<target>___<tool>`; the model only sees the bare name.

- One MCP session per call (`anyio.run`). Code nodes of the Strands Graph (Q12) run inside an
  event loop, where `anyio.run` is refused: there the call runs on a short-lived worker thread
  (`run_sync`). A request makes few calls (`agent.max_tool_calls` for the router): the
  handshake is bounded.
- The tool Lambda cuts results for an LLM (the Gateway has no "full" mode), so `call_full` is
  `call`: code paths see the same cut result as the model (get_clause `text` up to max_chars).
- Transport or protocol failure -> an UNAVAILABLE envelope (retryable). A refused call without an
  envelope (Cedar deny) -> FORBIDDEN. TODO(확인 필요, H-42): the shape of a Cedar deny on the
  wire (JSON-RPC error or an `is_error` result); both end in FORBIDDEN / UNAVAILABLE here.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import anyio
from mcp import Client, types

from agent.tools_local import model_specs, read_with
from rqa_common.enums import ErrorCode
from rqa_common.envelope import err, new_request_id
from rqa_common.errors import RqaError
from rqa_common.logging import get_logger
from tools import spec as tool_spec

Connect = Callable[[], Any]  # -> the `server` argument of mcp.Client (a Transport, or a Server)
_log = get_logger("agent.tools_gateway")


def run_sync(fn: Callable[..., Awaitable[Any]], *args: Any) -> Any:
    """`anyio.run(fn, *args)`, on a worker thread when this thread already runs an event loop."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return anyio.run(fn, *args)
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="rqa-mcp") as pool:
        return pool.submit(anyio.run, fn, *args).result()


def http_connect(url: str, token: str, timeout_s: float) -> Connect:  # pragma: no cover - HTTP
    """A streamable HTTP transport to `url` that carries the caller's bearer token."""
    import httpx2
    from mcp.client.streamable_http import streamable_http_client

    def connect() -> Any:
        client = httpx2.AsyncClient(
            headers={"Authorization": "Bearer " + token},
            timeout=httpx2.Timeout(timeout_s),
            follow_redirects=False,  # the token never goes to another host
        )
        return streamable_http_client(url, http_client=client)

    return connect


def envelope_of(result: types.CallToolResult) -> dict[str, Any]:
    """The tool's envelope from a call result (structured content, else the JSON text)."""
    found: Any = result.structured_content
    if not (isinstance(found, Mapping) and "status" in found):
        found = None
        for block in result.content:
            if isinstance(block, types.TextContent):
                try:
                    found = json.loads(block.text)
                except ValueError:
                    continue
                break
    if isinstance(found, Mapping) and found.get("status") in ("ok", "error"):
        return dict(found)
    if result.is_error:
        return dict(
            err(
                ErrorCode.FORBIDDEN,
                "the gateway refused the call",
                request_id=new_request_id(),
                hint="gateway",
            )
        )
    return dict(
        err(
            ErrorCode.UNAVAILABLE,
            "the gateway gave no envelope",
            request_id=new_request_id(),
            hint="gateway",
        )
    )


class GatewayTools:
    def __init__(self, connect: Connect, timeout_s: float = 30.0) -> None:
        self._connect = connect
        self._timeout_s = timeout_s

    def names(self) -> list[str]:
        return list(tool_spec.specs())

    def model_specs(self) -> list[dict[str, Any]]:
        return model_specs()

    async def _call(self, full: str, args: dict[str, Any]) -> types.CallToolResult:
        async with Client(self._connect()) as client:
            return await client.call_tool(full, args, read_timeout_seconds=self._timeout_s)

    def call(self, name: str, args: Mapping[str, Any]) -> dict[str, Any]:
        try:
            full = tool_spec.spec(name).gateway_name
        except RqaError as e:
            return dict(err(e.code, e.message, request_id=new_request_id(), hint=e.hint))
        try:
            result = run_sync(self._call, full, dict(args))
        except Exception as e:  # transport / protocol: the boundary, logged, retryable
            _log.event("gateway_call_failed", level="WARN", tool=name,
                       error_type=type(e).__name__, error=str(e)[:300])  # fmt: skip
            return dict(
                err(
                    ErrorCode.UNAVAILABLE,
                    "tool gateway unavailable",
                    request_id=new_request_id(),
                    hint="gateway",
                )
            )
        return envelope_of(result)

    def call_full(self, name: str, args: Mapping[str, Any]) -> dict[str, Any]:
        return self.call(name, args)

    def read(self, clause_ver_id: str) -> dict[str, Any]:
        return read_with(self.call_full, clause_ver_id)

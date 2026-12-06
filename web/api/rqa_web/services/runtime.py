"""Calling the AgentCore Runtime `rqa_qa_runtime` (11-web.md 4.1, 05-contracts.md 9.3, D-026 ·
D-065).

- `session_header(sub, session_id)` = `sha256(sub + ":" + session_id)` hex: `/api/chat` and
  `/stop` use this one function, so knowing someone else's `session_id` never reaches their
  Runtime session.
- `HttpRuntime`: `POST https://bedrock-agentcore.{region}.amazonaws.com/runtimes/{url-encoded
  ARN}/invocations` with the same access token as Bearer (the web role has no
  InvokeAgentRuntime permission) and `Accept: text/event-stream`; the body chunks come back as
  they are. Non-200 -> `RuntimeHttpError(status)`; connection failure or timeout ->
  `RuntimeHttpError(None)`. No retries (the same request never runs twice).
- `FakeRuntime` (`RQA_RUNTIME_PROFILE=fake`): replays contracts/examples/sse/*.txt (made by P06).
  The question picks the file: it contains `abort` / `error` / `out_of_scope` / `no_evidence` ->
  that file, else `ok.txt`. The fixture's `query_id` is replaced by the request's.
"""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import quote

import httpx

from rqa_common.config import bundle_path

SESSION_HEADER = "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id"
SSE_FIXTURE_DIR = "contracts/examples/sse"
FIXTURE_QUERY_ID = "22222222-2222-4222-8222-222222222222"
FIXTURE_CASES = ("abort", "error", "out_of_scope", "no_evidence")
# TODO(확인 필요, H-85): StopRuntimeSession path of the AgentCore data plane with a Bearer token.
STOP_SUFFIX = "/stopruntimesession"


def session_header(sub: str, session_id: str) -> str:
    """Runtime session header value bound to the user (D-065): 64 hex characters."""
    return hashlib.sha256((sub + ":" + session_id).encode("utf-8")).hexdigest()


class RuntimeHttpError(Exception):
    """The Runtime did not stream: HTTP status, or None for connection failure / timeout."""

    def __init__(self, status: int | None) -> None:
        super().__init__("runtime status " + str(status))
        self.status = status


@dataclass(frozen=True)
class Timeouts:
    connect_s: float = 5.0
    read_s: float = 75.0
    total_s: float = 100.0


class RuntimeClient(Protocol):
    def invoke(self, body: dict[str, Any], *, token: str, session: str) -> AsyncIterator[bytes]: ...

    async def stop(self, *, token: str, session: str) -> None: ...


def runtime_url(region: str, runtime_arn: str) -> str:
    return (
        "https://bedrock-agentcore."
        + region
        + ".amazonaws.com/runtimes/"
        + quote(runtime_arn, safe="")
        + "/invocations"
    )


class HttpRuntime:
    def __init__(
        self,
        *,
        region: str,
        runtime_arn: str,
        timeouts: Timeouts = Timeouts(),
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.url = runtime_url(region, runtime_arn)
        self.timeouts = timeouts
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        t = self.timeouts
        timeout = httpx.Timeout(t.read_s, connect=t.connect_s)
        return httpx.AsyncClient(timeout=timeout, transport=self._transport)

    @staticmethod
    def _headers(token: str, session: str) -> dict[str, str]:
        return {
            "Authorization": "Bearer " + token,
            SESSION_HEADER: session,
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        }

    async def invoke(
        self, body: dict[str, Any], *, token: str, session: str
    ) -> AsyncIterator[bytes]:
        try:
            async with (
                self._client() as client,
                client.stream(
                    "POST", self.url, json=body, headers=self._headers(token, session)
                ) as response,
            ):
                if response.status_code != 200:
                    await response.aread()
                    raise RuntimeHttpError(response.status_code)
                async for chunk in response.aiter_bytes():
                    yield chunk
        except httpx.HTTPError as e:
            raise RuntimeHttpError(None) from e

    async def stop(self, *, token: str, session: str) -> None:
        """StopRuntimeSession. A session that is gone already (404) counts as stopped."""
        url = self.url[: -len("/invocations")] + STOP_SUFFIX
        try:
            async with self._client() as client:
                response = await client.post(url, json={}, headers=self._headers(token, session))
        except httpx.HTTPError as e:
            raise RuntimeHttpError(None) from e
        if response.status_code not in (200, 202, 204, 404):
            raise RuntimeHttpError(response.status_code)


def fixture_name(question: str) -> str:
    lowered = question.lower()
    for case in FIXTURE_CASES:
        if case in lowered:
            return case + ".txt"
    return "ok.txt"


class FakeRuntime:
    """Replays the P06 SSE fixtures (local `uvicorn` and tests). `delay_s` between frames."""

    def __init__(self, root: Path | None = None, *, delay_s: float = 0.0) -> None:
        self.root = root or bundle_path(SSE_FIXTURE_DIR)
        self.delay_s = delay_s
        self.stopped: list[str] = []
        self.calls: list[dict[str, Any]] = []

    def frames(self, question: str, query_id: str) -> list[str]:
        text = (self.root / fixture_name(question)).read_text(encoding="utf-8")
        text = text.replace(FIXTURE_QUERY_ID, query_id)
        return [block + "\n\n" for block in text.split("\n\n") if block.strip()]

    async def invoke(
        self, body: dict[str, Any], *, token: str, session: str
    ) -> AsyncIterator[bytes]:
        self.calls.append({"body": dict(body), "session": session})
        for block in self.frames(str(body.get("question", "")), str(body.get("query_id", ""))):
            if self.delay_s:
                await asyncio.sleep(self.delay_s)
            yield block.encode("utf-8")

    async def stop(self, *, token: str, session: str) -> None:
        self.stopped.append(session)

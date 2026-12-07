"""`POST /api/chat` and `POST /api/chat/{session_id}/stop` (11-web.md 3 · 4.1, 05-contracts.md 5 ·
9.1 · 9.3, D-026 · D-054 · D-065): user+.

Order: token (401) -> `query_id` (UUID) -> body (400 INVALID, `X-Query-Id` on it) -> daily cap
(Q18: 429 QUOTA_EXCEEDED_DAILY, 503 when the count fails, services/quota.py) -> Runtime client
(500 CONFIG_ERROR when the ARN is unset) -> stream: `: ping` at once, the Runtime frames,
pings, errors of the 7.3 table. Every 400 and SSE response carries `X-Query-Id`. No retries.
`/stop`: the same `session_header()`, so only the caller's own session is reached; a session
that is already gone is still `{"stopped": true}` (idempotent).
The log line has `query_id`, path, status and latency; never the token or the question.
"""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from rqa_common.enums import ErrorCode
from rqa_common.errors import RqaError
from rqa_web.auth import Principal, require_role
from rqa_web.errors import (
    DETAIL_RUNTIME_REJECTED,
    DETAIL_RUNTIME_UNAVAILABLE,
    LOG,
    WebError,
    from_rqa,
    invalid,
)
from rqa_web.schemas import Stopped, check_session_id, parse_chat
from rqa_web.services import quota
from rqa_web.services.runtime import RuntimeHttpError, session_header
from rqa_web.services.sse import SSE_HEADERS, relay

router = APIRouter()
QUERY_ID_HEADER = "X-Query-Id"
BODY_MAX_BYTES = 16_384


@router.post("/chat")
async def chat(
    request: Request, principal: Annotated[Principal, Depends(require_role("user"))]
) -> StreamingResponse:
    started = time.monotonic()
    query_id = str(uuid.uuid4())
    headers = {QUERY_ID_HEADER: query_id}
    raw = await request.body()
    if len(raw) > BODY_MAX_BYTES:
        raise invalid("body", headers)
    try:
        body = parse_chat(json.loads(raw or b"null"))
    except json.JSONDecodeError as e:
        raise invalid("body", headers) from e
    except RqaError as e:
        raise from_rqa(e, headers) from e
    deps = request.app.state.deps
    try:
        quota.check(deps.sql(), principal.sub, deps.daily_limit())
        runtime = deps.runtime()
    except RqaError as e:
        raise from_rqa(e, headers) from e
    session = session_header(principal.sub, body.session_id)
    upstream = runtime.invoke(body.runtime_body(query_id), token=principal.token, session=session)

    async def stream() -> AsyncIterator[bytes]:
        try:
            async for chunk in relay(
                upstream, ping_interval_s=deps.ping_interval_s(), total_s=deps.total_s()
            ):
                yield chunk
        finally:
            LOG.event(
                "web.request",
                query_id=query_id,
                path="/api/chat",
                status=200,
                latency_ms=int((time.monotonic() - started) * 1000),
            )

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={**SSE_HEADERS, **headers}
    )


@router.post("/chat/{session_id}/stop", response_model=Stopped)
async def stop(
    session_id: str,
    request: Request,
    principal: Annotated[Principal, Depends(require_role("user"))],
) -> Stopped:
    try:
        check_session_id(session_id)
        runtime = request.app.state.deps.runtime()
    except RqaError as e:
        raise from_rqa(e) from e
    try:
        await runtime.stop(token=principal.token, session=session_header(principal.sub, session_id))
    except RuntimeHttpError as e:
        LOG.event("web.stop_failed", level="WARN", status=e.status)
        if e.status in (401, 403):
            raise WebError(ErrorCode.FORBIDDEN, DETAIL_RUNTIME_REJECTED) from e
        if e.status is None or e.status >= 500 or e.status == 429:
            raise WebError(ErrorCode.UNAVAILABLE, DETAIL_RUNTIME_UNAVAILABLE) from e
    return Stopped()

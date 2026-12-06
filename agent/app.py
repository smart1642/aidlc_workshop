"""AgentCore Runtime entry point `rqa_qa_runtime` (09-retrieval-agent.md 6, D-054 · D-065 · D-118).

`POST /invocations` with `{question, session_id, as_of?, kb?, query_id}` -> `text/event-stream`
with `event: <type>\\ndata: <json>\\n\\n` frames (written here, so FastAPI relays them as they are).
A bad body or a missing user gives one `error` event (INVALID / FORBIDDEN, `detail` = field).
No retries anywhere (the same request never runs twice). Locally: `python -m agent.app` serves
the same entry point on port 8080 with the fake wiring when RQA_RUNTIME_PROFILE=fake.
"""

from __future__ import annotations

import functools
from collections.abc import Iterator
from typing import Any

from agent.auth import bearer_token, identity
from agent.events import frame, frames
from agent.service import parse_request, stream
from agent.wiring import Wiring, fake_wiring
from rqa_common.config import settings
from rqa_common.errors import RqaError


@functools.lru_cache(maxsize=1)
def wiring() -> Wiring:
    """Built once per process: only stateless clients (each request gets new Agent and state)."""
    if settings().environ.get("RQA_RUNTIME_PROFILE") == "fake":
        return fake_wiring()[0]
    from agent.wiring import aws_wiring  # pragma: no cover - AWS only

    return aws_wiring()  # pragma: no cover


def error_frames(e: RqaError) -> Iterator[str]:
    yield frame(
        {
            "type": "error",
            "code": e.code.value,
            "retryable": e.retryable,
            "message": "요청을 처리하지 못했습니다.",
            "detail": e.hint or e.code.value.lower(),
        }
    )


def handle(
    payload: Any, headers: dict[str, str] | None, trace_id: str | None = None
) -> Iterator[str]:
    """SSE frames for one invocation (separate from the SDK for tests)."""
    try:
        if not isinstance(payload, dict):
            from rqa_common.errors import InvalidError

            raise InvalidError("body must be a JSON object", hint="body")
        sub, client_id = identity(headers)
        request = parse_request(payload, sub, trace_id, client_id=client_id)
        per_request = wiring().for_token(bearer_token(headers))  # Q13: the same token to rqa-gw
    except RqaError as e:
        return error_frames(e)
    return frames(stream(request, per_request))


def create_app() -> Any:  # pragma: no cover - needs the Runtime server
    from bedrock_agentcore.runtime import BedrockAgentCoreApp
    from starlette.responses import StreamingResponse

    app = BedrockAgentCoreApp()

    @app.entrypoint
    def invoke(payload: Any, context: Any) -> StreamingResponse:
        headers = dict(getattr(context, "request_headers", None) or {})
        trace = headers.get("X-Amzn-Trace-Id")
        return StreamingResponse(handle(payload, headers, trace), media_type="text/event-stream")

    return app


if __name__ == "__main__":  # pragma: no cover
    create_app().run()

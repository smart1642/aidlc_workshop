"""SSE relay of `POST /api/chat` (11-web.md 4.1, 05-contracts.md 5.1).

`relay(upstream)`:

1. `: ping` at once (the first byte; CloudFront's 30 s first-byte limit, received 12 #10);
2. the Runtime frames as they are, whole frames only (a chunk may end in the middle of a frame or
   a UTF-8 character; frames are cut at the blank line so a ping never lands inside one), unknown
   event types included;
3. `: ping` after `ping_interval_s` quiet seconds;
4. Runtime failure (connection, 4xx, 5xx, timeout, the total time limit) -> `event: error` of the
   7.3 table and the end; any other exception -> `error` `internal`.

No retries. When the Runtime ends without an end event, the stream just ends (the SPA turns that
into UNAVAILABLE `stream_closed`).
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator, Callable
from typing import Any

from rqa_web.errors import LOG, internal_event, runtime_error_event
from rqa_web.services.runtime import RuntimeHttpError

PING = b": ping\n\n"
FRAME_END = b"\n\n"
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


def frame(event: dict[str, Any]) -> bytes:
    data = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
    return ("event: " + str(event["type"]) + "\ndata: " + data + "\n\n").encode("utf-8")


async def relay(
    upstream: AsyncIterator[bytes],
    *,
    ping_interval_s: float,
    total_s: float,
    clock: Callable[[], float] | None = None,
) -> AsyncIterator[bytes]:
    loop = asyncio.get_running_loop()
    now = clock or loop.time
    deadline = now() + total_s
    yield PING
    buffer = b""
    pending: asyncio.Future[bytes] | None = None
    iterator = upstream.__aiter__()
    try:
        while True:
            left = deadline - now()
            if left <= 0:
                yield frame(runtime_error_event(None))
                return
            if pending is None:
                pending = asyncio.ensure_future(iterator.__anext__())
            done, _ = await asyncio.wait({pending}, timeout=min(ping_interval_s, left))
            if not done:
                if deadline - now() > 0:
                    yield PING
                continue
            task, pending = pending, None
            try:
                chunk = task.result()
            except StopAsyncIteration:
                if buffer.strip():
                    yield buffer + (b"" if buffer.endswith(FRAME_END) else FRAME_END)
                return
            buffer += chunk.replace(b"\r\n", b"\n")
            cut = buffer.rfind(FRAME_END)
            if cut >= 0:
                whole, buffer = buffer[: cut + len(FRAME_END)], buffer[cut + len(FRAME_END) :]
                yield whole
    except RuntimeHttpError as e:
        LOG.event("web.runtime_error", level="WARN", status=e.status)
        yield frame(runtime_error_event(e.status))
    except Exception as e:  # any other failure after the stream started (7.3 `internal`)
        LOG.event("web.relay_error", level="ERROR", error=type(e).__name__)
        yield frame(internal_event())
    finally:
        if pending is not None and not pending.done():
            pending.cancel()
        aclose = getattr(iterator, "aclose", None)
        if aclose is not None:
            with contextlib.suppress(RuntimeError, RuntimeHttpError):
                await aclose()

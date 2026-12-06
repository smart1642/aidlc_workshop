"""One request end to end, shared by the Runtime entry (`agent/app.py`) and the CLI
(09-retrieval-agent.md 1.1 · 8.1 · 8.3).

`answer(request, wiring, emit)`: wake Aurora (`SELECT 1`, next to the query node), run the flow,
then write `app.query_log`, the Memory turn (Q14, memory clients only) and one JSON log line.
`stream(request, wiring)` runs `answer` in a thread and yields the events as they come (the
Runtime streams them as SSE frames).
"""

from __future__ import annotations

import queue
import re
import threading
import uuid
from collections.abc import Iterator, Mapping
from typing import Any

from agent import log_fields, prompts, query_log
from agent.evidence import evidence_chars
from agent.flow import run
from agent.memory import save_turn
from agent.state import Emit, Request, RequestState
from agent.wiring import Wiring
from rqa_common.errors import InvalidError
from rqa_common.logging import get_logger, log_context

MAX_QUESTION = 2000
_UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{12}$"
)
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_log = get_logger("agent")


def parse_request(
    body: Mapping[str, Any],
    user_sub: str,
    trace_id: str | None = None,
    *,
    client_id: str | None = None,
) -> Request:
    """The request body of 09 6 -> Request (InvalidError naming the field). `user_sub` and
    `client_id` come from the verified token, never from the body."""
    question = body.get("question")
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= MAX_QUESTION:
        raise InvalidError("question must be 1..2000 characters", hint="question")
    session_id = str(body.get("session_id") or "")
    query_id = str(body.get("query_id") or "")
    for name, value in (("session_id", session_id), ("query_id", query_id)):
        if not _UUID_RE.match(value):
            raise InvalidError(name + " must be a UUID", hint=name)
    as_of = body.get("as_of")
    if as_of is not None and (not isinstance(as_of, str) or not _DATE_RE.match(as_of)):
        raise InvalidError("as_of must be YYYY-MM-DD", hint="as_of")
    kb = body.get("kb") or "main"
    if kb != "main":
        raise InvalidError("kb must be main until R07", hint="kb")
    if not user_sub:
        raise InvalidError("no user", hint="user_sub")
    return Request(
        question=question.strip(),
        session_id=session_id,
        query_id=query_id,
        user_sub=user_sub,
        as_of=as_of,
        kb=kb,
        trace_id=trace_id,
        client_id=client_id or None,
    )


def model_cfg(models: Any) -> dict[str, Any]:
    """`query_log.model_cfg`: per node model_id, effort, max_tokens, source and prompt_version."""
    out: dict[str, Any] = {}
    versions = prompts.versions()
    for node in ("query", "router", "evaluate", "compose"):
        cfg = models.get(node)
        out[node] = {**cfg.log_fields(), "prompt_version": versions[node]}
    return out


def _wake(wiring: Wiring) -> None:
    if wiring.wake is None:
        return
    try:
        wiring.wake.query("SELECT 1 AS one")
    except Exception as e:  # the tools retry on their own; this only starts the resume
        _log.event("aurora_wake_failed", level="WARN", error_type=type(e).__name__)


def answer(request: Request, wiring: Wiring, emit: Emit) -> RequestState:
    with log_context(query_id=request.query_id, trace_id=request.trace_id):
        waker = threading.Thread(target=_wake, args=(wiring,), daemon=True)
        waker.start()
        state = run(request, wiring.deps, emit)
        cfg = model_cfg(wiring.deps.models)
        query_log.write(wiring.log_sql, state, cfg)
        save_turn(state, wiring.deps.memory, wiring.deps.memory_clients)
        log_fields.emit_metrics(state)  # Q18 AG-17: EMF per request
        end = state.end_event or {}
        _log.event(
            "request",
            user_sub=request.user_sub,
            n_tool_calls=state.budget.tool_calls,
            n_llm_calls=state.budget.llm_calls,
            tokens=log_fields.tokens_field(state),
            limit_hit=state.budget.hit,
            latency_ms=int(state.budget.elapsed() * 1000),
            as_of_source=state.as_of_source,
            evidence_chars=evidence_chars(state),
            evidence_truncated=state.evidence_truncated,
            cannot_answer_reason=end.get("cannot_answer_reason"),
            abort_reason=end.get("reason") if end.get("type") == "abort" else None,
            error_code=end.get("code") if end.get("type") == "error" else None,
            prompt_version=prompts.load("compose").version,
            model_id=cfg["compose"]["model_id"],
        )
        return state


_DONE = object()


def stream(request: Request, wiring: Wiring) -> Iterator[dict[str, Any]]:
    events: queue.Queue[Any] = queue.Queue()

    def work() -> None:
        try:
            answer(request, wiring, events.put)
        finally:
            events.put(_DONE)

    threading.Thread(target=work, daemon=True).start()
    while True:
        item = events.get()
        if item is _DONE:
            return
        yield item


def new_ids() -> tuple[str, str]:
    """(session_id, query_id) for a local run."""
    return str(uuid.uuid4()), str(uuid.uuid4())

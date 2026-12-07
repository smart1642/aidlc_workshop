"""Conversation memory of the agent (09-retrieval-agent.md 11.2 · 1.3, GR-28 · GR-32, Q14, D-084 ·
D-143). The only place the agent calls the `Memory` port.

- Who uses it (`use_memory`): only a request whose verified token `client_id` is one of the
  memory clients (the SPA client, `RQA_MEMORY_CLIENT_IDS`). Machine clients (M2M), evaluation
  runs and the CLI have no such client and skip both reading and writing (D-084).
- Reading (`load_turn`): only from the `query` node, and only when the question has a deictic
  expression ("그 조항", "그럼", "that clause" ...). The newest turn of the session is used:
  its question, cited `clause_ver_id`, `as_of` (when it was not the today default), filters and
  `question_type` go to the query model (`previous_turn`); the code then inherits the agency /
  doc_type filters the new plan left empty and gives `as_of` to `resolve_as_of` as the memory
  value (request > question > memory > default, D-056). A read failure is logged and the request
  goes on without memory.
- Writing (`save_turn`): after the end event, for a `final` that Guardrails G1 did not block:
  the (masked) question and the structured values only. The answer text is never stored.
  A write failure is logged and never changes the answer.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from agent.state import Request, RequestState
from rqa_common.config import thresholds
from rqa_common.logging import get_logger
from rqa_common.ports import Memory

_log = get_logger("agent.memory")
DEICTIC_RE = re.compile(
    r"(?<![가-힣])(그|이|해당|위|앞의|방금)\s*(조항|조문|규정|규칙|문서|가이드라인|가이던스|지침|부분|내용|항목|절|판)"
    r"|(^|[\s,])(그럼|그러면|그렇다면|그건|그것은|그때는?|그 때는?)(?=[\s,?]|$)"
    r"|\b(that|this|the same|those|these)\s+(clause|section|article|rule|guidance|document"
    r"|provision|paragraph|version)s?\b"
    r"|^\s*(then|and then|what about|how about)\b",
    re.IGNORECASE,
)
INHERITED_FILTERS = ("agency", "doc_type")


def parse_client_ids(value: str | None) -> frozenset[str]:
    """`RQA_MEMORY_CLIENT_IDS` (comma separated) -> the set of memory clients."""
    return frozenset(v.strip() for v in (value or "").split(",") if v.strip())


def use_memory(request: Request, memory: Memory | None, clients: Iterable[str]) -> bool:
    """Memory is read and written only for a memory client (D-084); never without a user."""
    return (
        memory is not None
        and bool(request.client_id)
        and request.client_id in set(clients)
        and bool(request.user_sub)
    )


def has_deictic(question: str) -> bool:
    return bool(DEICTIC_RE.search(question))


def load_turn(state: RequestState, memory: Memory | None, clients: Iterable[str]) -> None:
    """The newest turn of the session into `state.memory_turn` (query node only)."""
    info: dict[str, Any] = {"enabled": use_memory(state.request, memory, clients)}
    state.answer_basis["memory"] = info
    if memory is None or not info["enabled"]:
        return
    if not has_deictic(state.request.question):
        info["read"] = False
        return
    info["read"] = True
    try:
        turns = memory.recent(
            state.request.user_sub,
            state.request.session_id,
            thresholds().get_int("memory.max_turns"),
        )
    except Exception as e:  # memory is a convenience: go on without it
        _log.event("memory_read_failed", level="WARN", error_type=type(e).__name__)
        info["error"] = type(e).__name__
        return
    info["turns"] = len(turns)
    if turns:
        state.memory_turn = turns[0]


def previous_turn(state: RequestState) -> dict[str, Any] | None:
    """What the query model sees of the previous turn (no answer text exists to show)."""
    turn = state.memory_turn
    if not turn:
        return None
    meta = turn.get("meta") or {}
    filters = meta.get("filters") or {}
    return {
        "question": str(turn.get("question") or "")[:500],
        "as_of": memory_as_of(state),
        "filters": {k: filters.get(k) for k in INHERITED_FILTERS},
        "question_type": meta.get("question_type"),
        "cited_clause_ver_ids": list(meta.get("cited") or [])[:8],
    }


def memory_as_of(state: RequestState) -> str | None:
    """The previous turn's `as_of`, unless it was only the today default."""
    meta = (state.memory_turn or {}).get("meta") or {}
    if meta.get("as_of_source") in (None, "default"):
        return None
    value = meta.get("as_of")
    return str(value) if value else None


def inherit_filters(state: RequestState) -> list[str]:
    """Agency / doc_type of the previous turn where the new plan has none. Returns the keys."""
    meta = (state.memory_turn or {}).get("meta") or {}
    previous = meta.get("filters") or {}
    if not state.plan or state.plan_failed:
        return []
    filters = state.plan.setdefault("filters", {"include_draft": False})
    taken = []
    for key in INHERITED_FILTERS:
        if not filters.get(key) and previous.get(key):
            filters[key] = list(previous[key])
            taken.append(key)
    if taken:
        state.answer_basis.setdefault("memory", {})["inherited"] = taken
    return taken


def turn_of(state: RequestState) -> dict[str, Any]:
    """The turn written after the request: question + structured values (D-084)."""
    filters = (state.plan or {}).get("filters") or {}
    final = state.final or {}
    return {
        "question": state.request.question,
        "meta": {
            "query_id": state.request.query_id,
            "as_of": state.as_of,
            "as_of_source": state.as_of_source,
            "filters": {
                "agency": filters.get("agency"),
                "doc_type": filters.get("doc_type"),
                "include_draft": bool(filters.get("include_draft")),
            },
            "question_type": state.question_type,
            "cited": [str(c["clause_ver_id"]) for c in final.get("citations") or []],
        },
    }


def save_turn(state: RequestState, memory: Memory | None, clients: Iterable[str]) -> bool:
    """Append the turn after a `final` (not after G1 blocked it). True when written."""
    if memory is None or not use_memory(state.request, memory, clients):
        return False
    end = state.end_event or {}
    if end.get("type") != "final" or state.guard_blocked == "input":
        return False
    try:
        memory.append(state.request.user_sub, state.request.session_id, turn_of(state))
    except Exception as e:  # the answer is already out
        _log.event("memory_write_failed", level="WARN", error_type=type(e).__name__)
        return False
    return True

"""Evidence step (09-retrieval-agent.md 1.1 step 5, GR-23, D-062). Code only, no LLM, no stage.

Candidates = the router's `used` ∩ `returned` (in score order); when that is empty or `used` is
broken, the top `agent.evidence.fallback_top` of `returned`. Full records come from the
`ClauseStore` (code lookups, `agent.max_code_calls`); a record that cannot be read is left out
and noted in `tool_errors`. Drafts only with `include_draft`. Size caps of 1.2: a long clause
keeps its head sentence and the matched pieces with one piece on each side; clauses with lower
scores are dropped first when the total is over.
"""

from __future__ import annotations

from typing import Any

from agent.ports import ClauseStore
from agent.state import RequestState, ToolCallLog
from glue.curated_build import cut_pieces, head_sentence
from rqa_common.config import thresholds
from rqa_common.errors import RqaError


def candidates(state: RequestState) -> list[str]:
    ranked = sorted(state.returned, key=lambda c: -state.returned[c].best_score)
    if state.used:
        picked = [c for c in ranked if c in set(state.used)]
        if picked:
            return picked
    return ranked[: state.budget.limits.fallback_top]


def shorten(text: str, piece_nos: list[int], max_chars: int, head_chars: int) -> str:
    """A clause over `max_chars`: head sentence + matched pieces ±1, then cut to `max_chars`."""
    if len(text) <= max_chars:
        return text
    pieces = cut_pieces(text, thresholds().get_int("curated.piece_max_tokens"))
    keep: set[int] = set()
    for no in piece_nos or [1]:
        keep.update(i for i in (no - 2, no - 1, no) if 0 <= i < len(pieces))
    parts = [pieces[i] for i in sorted(keep)] or [text]
    head = head_sentence(text, head_chars)
    joined = "\n".join(parts)
    out = joined if joined.startswith(head) else head + "\n…\n" + joined
    return out[:max_chars]


def build_evidence(state: RequestState, store: ClauseStore) -> RequestState:
    limits = state.budget.limits
    total = 0
    for cvid in candidates(state):
        if len(state.evidence) >= limits.max_clauses:
            state.evidence_truncated = True
            break
        record = state.evidence_cache.get(cvid)
        if record is None:
            if state.budget.code_calls >= limits.max_code_calls:
                state.evidence_truncated = True
                break
            state.budget.code_calls += 1
            try:
                record = store.read(cvid)
            except RqaError as e:
                state.tool_errors.append(
                    {"tool": "get_clause", "code": e.code.value, "retryable": e.retryable}
                )
                state.tool_log.append(
                    ToolCallLog(
                        "get_clause",
                        {"clause_ver_id": cvid},
                        "code",
                        "error",
                        e.code.value,
                        why="evidence",
                    )
                )
                continue
            state.tool_log.append(
                ToolCallLog(
                    "get_clause", {"clause_ver_id": cvid}, "code", "ok", None, 1, "evidence", cvid
                )
            )
            state.evidence_cache[cvid] = record
        if record.get("doc_status") == "draft" and not state.include_draft:
            continue
        entry = state.returned[cvid]
        body = shorten(
            str(record.get("text") or ""),
            entry.piece_nos,
            limits.max_chars_per_clause,
            limits.head_chars,
        )
        if total + len(body) > limits.max_chars_total:
            state.evidence_truncated = True
            continue
        total += len(body)
        state.evidence.append({"clause_ver_id": cvid, "record": record, "body": body})
    return state


def evidence_chars(state: RequestState) -> int:
    return sum(len(e["body"]) for e in state.evidence)


def display_fields(record: dict[str, Any]) -> dict[str, Any]:
    """The fields shown to compose next to the text (no LLM-made dates, 05 6)."""
    return {
        "agency": record.get("agency"),
        "section_path": record.get("section_path"),
        "version_id": record.get("version_id"),
        "version_label": record.get("version_label"),
        "valid_from": record.get("valid_from"),
        "valid_to": record.get("valid_to"),
        "version_basis": record.get("version_basis"),
        "window_state": record.get("window_state"),
        "doc_status": record.get("doc_status"),
    }

"""Guardrails G1 · G2 in the request flow (09-retrieval-agent.md 11.1 · 5.2 ranks 1 · 7, Q14,
D-142). The only place the agent calls the `Guardrail` port.

- G1 (`check_input`, start of the `query` node, before any model call): the question goes to
  `rqa-input-guard`. A blocking policy (prompt attack) ends the request with
  `final{cannot_answer, guardrail}` (never `error`). Masked e-mail / phone replace the question for
  the rest of the request (model, `app.query_log`, Memory).
- G2 (`check_output`, `verify` node, after the citation check and before `final`): the verified
  answer goes to `rqa-output-guard` with the cited clause texts as the grounding source and the
  question as the query. A denied topic or word blocks (`cannot_answer_reason = guardrail`).
  The grounding score is compared with `guardrails.grounding_min` and blocks only when
  `guardrails.grounding_enforce` is on (record first, 09 11.1).
- A guard call that fails raises its RqaError: the flow ends with `error{code, retryable}`
  (never an unchecked answer). No guard adapter (feature `guardrails` off, local runs without a
  fake) = no check.
- `answer_basis.guard_input` / `guard_output` keep what was decided (no text, only flags and
  scores) for `app.query_log`.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Any

from agent.state import RequestState
from rqa_common.config import Thresholds, thresholds
from rqa_common.ports import Guardrail


@dataclass(frozen=True)
class GuardCfg:
    grounding_min: float
    grounding_enforce: bool
    max_source_chars: int
    max_query_chars: int
    max_answer_chars: int

    @classmethod
    def from_thresholds(cls, t: Thresholds | None = None) -> GuardCfg:
        t = t or thresholds()
        return cls(
            grounding_min=t.get_float("guardrails.grounding_min"),
            grounding_enforce=bool(t["guardrails.grounding_enforce"]),
            max_source_chars=t.get_int("guardrails.max_source_chars"),
            max_query_chars=t.get_int("guardrails.max_query_chars"),
            max_answer_chars=t.get_int("guardrails.max_answer_chars"),
        )


def check_input(state: RequestState, guard: Guardrail | None) -> bool:
    """Guardrails G1 on the question. True = blocked (the caller sends `final{guardrail}`)."""
    if guard is None:
        return False
    result = guard.apply("input", state.request.question)
    state.answer_basis["guard_input"] = result.as_log()
    if result.blocked_by:
        state.guard_blocked = "input"
        return True
    if result.masked_text and result.masked_text.strip():
        state.request = dataclasses.replace(state.request, question=result.masked_text.strip())
    return False


def grounding_source(state: RequestState, citations: list[dict[str, Any]]) -> str:
    """The original texts of the cited clauses (each once, in citation order)."""
    texts: list[str] = []
    seen: set[str] = set()
    for c in citations:
        cvid = str(c.get("clause_ver_id") or "")
        if cvid in seen:
            continue
        seen.add(cvid)
        text = str((state.evidence_cache.get(cvid) or {}).get("text") or "")
        if text.strip():
            texts.append(text.strip())
    return "\n\n".join(texts)


def check_output(
    state: RequestState,
    guard: Guardrail | None,
    answer: str,
    citations: list[dict[str, Any]],
    cfg: GuardCfg | None = None,
) -> bool:
    """Guardrails G2 on the verified answer. True = blocked (`final{guardrail}`)."""
    if guard is None:
        return False
    cfg = cfg or GuardCfg.from_thresholds()
    source = grounding_source(state, citations)
    question = state.request.question
    cut = (
        len(source) > cfg.max_source_chars
        or len(question) > cfg.max_query_chars
        or len(answer) > cfg.max_answer_chars
    )
    result = guard.apply(
        "output",
        answer[: cfg.max_answer_chars],
        grounding_source=source[: cfg.max_source_chars] or None,
        query=question[: cfg.max_query_chars],
    )
    low = result.grounding is not None and result.grounding < cfg.grounding_min
    blocked = bool(result.blocked_by) or (cfg.grounding_enforce and low)
    state.answer_basis["guard_output"] = {
        **result.as_log(),
        "grounding_low": low,
        "enforced": cfg.grounding_enforce,
        "cut": cut,
    }
    if blocked:
        state.guard_blocked = "output"
    return blocked

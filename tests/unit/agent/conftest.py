"""Shared helpers for the agent tests: fixed ids and dates, a scripted model, the fake corpus."""

from __future__ import annotations

import datetime as dt
import json
from collections import deque
from collections.abc import Callable
from typing import Any

import pytest

from agent.fake import CorpusKb, CorpusSql, load_corpus
from agent.flow import AgentDeps
from agent.state import Budget, Limits, Request, RequestState, ReturnedEntry
from agent.tools_local import LocalTools
from agent.wiring import Wiring, fake_wiring
from rqa_common.models import StaticModels
from tools.common import ToolDeps
from tools.spec import FIRST_PHASE_TOOLS as FIRST_PHASE

TODAY = dt.date(2026, 3, 1)
SESSION_ID = "11111111-1111-4111-8111-111111111111"
QUERY_ID = "22222222-2222-4222-8222-222222222222"
CV_NEW = "MFDS/MFDS-GMP-REG/제12조의2@2024-08-01"
CV_OLD = "MFDS/MFDS-GMP-REG/제12조의2@2021-03-01"
CV_ART5 = "MFDS/MFDS-GMP-REG/제5조@2021-03-01"
CV_FDA = "FDA/FDA-21CFR211/211.68@2023-01-01"


def make_request(question: str, as_of: str | None = None) -> Request:
    return Request(
        question=question,
        session_id=SESSION_ID,
        query_id=QUERY_ID,
        user_sub="user-1",
        as_of=as_of,
        trace_id="trace-1",
    )


def fixed_wiring(clock: Callable[[], float] | None = None) -> tuple[Wiring, CorpusSql, CorpusKb]:
    """The fake wiring with today fixed (and optionally a fake clock)."""
    wiring, sql, kb = fake_wiring()
    wiring.deps.today = lambda: TODAY
    wiring.deps.tools.deps.today = lambda: TODAY
    wiring.deps.clock = clock
    return wiring, sql, kb


def corpus_tools() -> tuple[LocalTools, CorpusSql, CorpusKb]:
    corpus = load_corpus()
    sql, kb = CorpusSql(corpus), CorpusKb(corpus)
    return LocalTools(ToolDeps(sql=sql, kb=kb, today=lambda: TODAY)), sql, kb


class FirstPhaseTools(LocalTools):
    """The tool set before Q13 (3 tools): keeps the impact downgrade path covered."""

    def names(self) -> list[str]:
        return [n for n in super().names() if n in FIRST_PHASE]

    def model_specs(self) -> list[dict[str, Any]]:
        return [s for s in super().model_specs() if s["name"] in FIRST_PHASE]


def first_phase_tools() -> FirstPhaseTools:
    corpus = load_corpus()
    deps = ToolDeps(sql=CorpusSql(corpus), kb=CorpusKb(corpus), today=lambda: TODAY)
    return FirstPhaseTools(deps)


def text_of(messages: list[dict[str, Any]]) -> str:
    return "\n".join(
        str(b.get("text", "")) for m in messages for b in m.get("content") or [] if "text" in b
    )


def tool_use(name: str, args: dict[str, Any], n: int = 1) -> dict[str, Any]:
    block = {"toolUse": {"toolUseId": "t-" + str(n), "name": name, "input": args}}
    return {
        "output": {"message": {"role": "assistant", "content": [block]}},
        "stopReason": "tool_use",
        "usage": {"inputTokens": 10, "outputTokens": 5},
    }


def end_turn(text: str) -> dict[str, Any]:
    return {
        "output": {"message": {"role": "assistant", "content": [{"text": text}]}},
        "stopReason": "end_turn",
        "usage": {"inputTokens": 10, "outputTokens": 5},
    }


def plan(question: str, **over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "question_type": "clause_search",
        "sub_questions": [{"text": question}],
        "queries": {"ko": question, "en": question},
        "filters": {"as_of": None, "agency": None, "doc_type": None, "include_draft": False},
        "clause_refs": [],
        "out_of_scope": False,
    }
    base.update(over)
    return base


SUFFICIENT = {"sufficient": True, "missing": [], "followup_query": None, "reason": None}


class ScriptLLM:
    """Gives back scripted outputs per node; records every call (messages included).

    `evaluate` (Q12) answers `SUFFICIENT` when nothing is scripted for it, so the P06-era tests
    keep their scripts; tests of the evaluate node script it.
    """

    def __init__(
        self,
        query: list[Any] | None = None,
        router: list[Any] | None = None,
        compose: list[Any] | None = None,
        evaluate: list[Any] | None = None,
    ) -> None:
        self.queues: dict[str, deque[Any]] = {
            "query": deque(query or []),
            "router": deque(router or []),
            "compose": deque(compose or []),
            "evaluate": deque(evaluate or []),
        }
        self.calls: list[tuple[str, list[dict[str, Any]]]] = []

    def _next(self, node: str, messages: list[dict[str, Any]]) -> Any:
        self.calls.append((node, json.loads(json.dumps(messages, default=str))))
        queue = self.queues[node]
        if not queue and node == "evaluate":
            return dict(SUFFICIENT)
        if not queue:
            raise AssertionError("no scripted output left for " + node)
        item = queue.popleft()
        if isinstance(item, Exception):
            raise item
        return item(messages) if callable(item) else item

    def structured(self, node: str, messages: Any, schema: Any, **_: Any) -> Any:
        return self._next(node, messages)

    def converse(self, node: str, messages: Any, **_: Any) -> Any:
        return self._next(node, messages)

    def texts(self, node: str) -> list[str]:
        return [text_of(m) for n, m in self.calls if n == node]


def script_deps(llm: Any, tools: LocalTools | None = None) -> AgentDeps:
    return AgentDeps(
        llm=llm, tools=tools or corpus_tools()[0], models=StaticModels(), today=lambda: TODAY
    )


def new_state(question: str = "질문", **over: Any) -> RequestState:
    state = RequestState(
        request=make_request(question),
        emit=lambda e: None,
        budget=Budget(Limits.from_thresholds()),
        suffix="abcd1234",
        today=TODAY.isoformat(),
        as_of=TODAY.isoformat(),
    )
    for k, v in over.items():
        setattr(state, k, v)
    return state


def returned(*items: tuple[str, str, str | None, float | None]) -> dict[str, ReturnedEntry]:
    out: dict[str, ReturnedEntry] = {}
    for cvid, tool, as_of, score in items:
        out.setdefault(cvid, ReturnedEntry()).add(tool, as_of, score)
    return out


@pytest.fixture
def events() -> list[dict[str, Any]]:
    return []

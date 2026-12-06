"""Request state passed between the nodes (09-retrieval-agent.md 1.1 · 1.2, GR-29, D-092).

Every node is a function `RequestState -> RequestState`; `agent/flow.py` runs them as a Strands
Graph of 6 nodes since Q12 (`agent/graph.py`). One state per request: nothing is shared between
requests (GR-33).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from rqa_common.config import Thresholds, thresholds

Emit = Callable[[dict[str, Any]], None]


@dataclass(frozen=True)
class Request:
    """Request body of 09 6 (`user_sub` comes from the verified token, never from the body)."""

    question: str
    session_id: str
    query_id: str
    user_sub: str
    as_of: str | None = None
    kb: str = "main"
    trace_id: str | None = None
    client_id: str | None = None  # Q14: token `client_id` (memory only for the SPA client, D-084)


@dataclass(frozen=True)
class Limits:
    timeout_s: float
    router_deadline_s: float
    compose_min_remaining_s: float
    max_tool_calls: int
    max_code_calls: int
    max_llm_calls: int
    llm_timeout_s: dict[str, float]
    max_clauses: int
    max_chars_per_clause: int
    max_chars_total: int
    fallback_top: int
    head_chars: int
    low_evidence_max: float
    edge_low_confidence: float
    checks_enforce: bool
    rrf_k: int
    max_tokens_total: int = 0  # Q12; 0 = record only
    max_research: int = 2
    max_evaluate_calls: int = 2
    max_node_executions: int = 8
    tau_rerank: float = 0.3

    @classmethod
    def from_thresholds(cls, t: Thresholds | None = None) -> Limits:
        t = t or thresholds()
        return cls(
            timeout_s=t.get_float("agent.timeout_s"),
            router_deadline_s=t.get_float("agent.router_deadline_s"),
            compose_min_remaining_s=t.get_float("agent.compose_min_remaining_s"),
            max_tool_calls=t.get_int("agent.max_tool_calls"),
            max_code_calls=t.get_int("agent.max_code_calls"),
            max_llm_calls=t.get_int("agent.max_llm_calls"),
            llm_timeout_s={
                n: t.get_float("agent.llm_timeout_s." + n)
                for n in ("query", "router", "compose", "evaluate")
            },
            max_clauses=t.get_int("agent.evidence.max_clauses"),
            max_chars_per_clause=t.get_int("agent.evidence.max_chars_per_clause"),
            max_chars_total=t.get_int("agent.evidence.max_chars_total"),
            fallback_top=t.get_int("agent.evidence.fallback_top"),
            head_chars=t.get_int("agent.evidence.head_chars"),
            low_evidence_max=t.get_float("agent.low_evidence_max"),
            edge_low_confidence=t.get_float("agent.edge_low_confidence"),
            checks_enforce=bool(t["agent.checks.enforce"]),
            rrf_k=t.get_int("search.rrf_k"),
            max_tokens_total=t.get_int("agent.max_tokens_total"),
            max_research=t.get_int("agent.max_research"),
            max_evaluate_calls=t.get_int("agent.max_evaluate_calls"),
            max_node_executions=t.get_int("agent.max_node_executions"),
            tau_rerank=t.get_float("search.tau.rerank"),
        )


# LLM calls kept back (09 1.2, D-102): compose 2 (first + schema re-ask); Q12 also evaluate 2,
# so the router gets the remaining calls minus 4.
COMPOSE_RESERVED_LLM_CALLS = 2
EVALUATE_RESERVED_LLM_CALLS = 2
ROUTER_RESERVED_LLM_CALLS = COMPOSE_RESERVED_LLM_CALLS + EVALUATE_RESERVED_LLM_CALLS


@dataclass
class Budget:
    """Counters of 1.2. `clock` is monotonic seconds (tests pass a fake one)."""

    limits: Limits
    clock: Callable[[], float] = time.monotonic
    started: float = 0.0
    tool_calls: int = 0
    code_calls: int = 0
    llm_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    hit: str | None = None  # first limit reached: tool_calls / llm_calls / router_deadline
    # Q18 AG-17: in + out tokens per node (explore = query / router / evaluate, write = compose)
    tokens_by_node: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.started:
            self.started = self.clock()

    def elapsed(self) -> float:
        return self.clock() - self.started

    def remaining(self) -> float:
        return self.limits.timeout_s - self.elapsed()

    def timed_out(self) -> bool:
        return self.remaining() <= 0

    def router_open(self) -> bool:
        if self.elapsed() >= self.limits.router_deadline_s:
            self.hit = self.hit or "router_deadline"
            return False
        return True

    def llm_left(self, reserve: int = 0) -> bool:
        if self.llm_calls + reserve >= self.limits.max_llm_calls:
            self.hit = self.hit or "llm_calls"
            return False
        return True

    def can_compose(self) -> bool:
        return self.remaining() >= self.limits.compose_min_remaining_s

    def llm_timeout(self, node: str) -> float:
        return max(0.0, min(self.limits.llm_timeout_s.get(node, 15.0), self.remaining()))

    def tokens_total(self) -> int:
        return self.tokens_in + self.tokens_out

    def tokens_over(self) -> bool:
        """Q12 token budget (D-058): in + out over `agent.max_tokens_total` (0 = no budget)."""
        limit = self.limits.max_tokens_total
        return bool(limit) and self.tokens_total() > limit

    def count_llm(self, usage: dict[str, Any] | None, node: str | None = None) -> None:
        self.llm_calls += 1
        if usage:
            tokens_in = int(usage.get("inputTokens") or 0)
            tokens_out = int(usage.get("outputTokens") or 0)
            self.tokens_in += tokens_in
            self.tokens_out += tokens_out
            key = node or "other"
            self.tokens_by_node[key] = self.tokens_by_node.get(key, 0) + tokens_in + tokens_out


@dataclass
class ReturnedEntry:
    """`returned[clause_ver_id]`: every path that brought the clause (5.1 step 2 and 7)."""

    paths: list[dict[str, Any]] = field(default_factory=list)  # {tool, as_of, score}
    title: str | None = None
    best_score: float = 0.0
    piece_nos: list[int] = field(default_factory=list)

    def add(self, tool: str, as_of: str | None, score: float | None) -> None:
        path = {"tool": tool, "as_of": as_of, "score": score}
        if path not in self.paths:
            self.paths.append(path)
        if score is not None and score > self.best_score:
            self.best_score = score


@dataclass
class ToolCallLog:
    tool: str
    args: dict[str, Any]
    by: str  # llm or code
    status: str
    error_code: str | None = None
    n_items: int | None = None
    why: str | None = None  # Q18 AG-17 `tool_why`: the code path that made the call
    top: str | None = None  # Q18 AG-17 `tool_result.top`: first clause_ver_id returned


@dataclass
class RequestState:
    request: Request
    emit: Emit
    budget: Budget
    plan: dict[str, Any] | None = None
    plan_failed: bool = False
    today: str = ""
    as_of: str = ""
    as_of_source: str = "default"
    time_unresolved: bool = False
    returned: dict[str, ReturnedEntry] = field(default_factory=dict)
    used: list[str] | None = None
    evidence: list[dict[str, Any]] = field(default_factory=list)
    evidence_cache: dict[str, dict[str, Any]] = field(default_factory=dict)
    evidence_truncated: bool = False
    nearest_prior: list[dict[str, Any]] = field(default_factory=list)
    revision_steps: list[dict[str, Any]] = field(default_factory=list)
    tool_errors: list[dict[str, Any]] = field(default_factory=list)
    tool_log: list[ToolCallLog] = field(default_factory=list)
    compose: dict[str, Any] | None = None
    refused: bool = False
    final: dict[str, Any] | None = None
    end_event: dict[str, Any] | None = None
    prompt_versions: dict[str, str] = field(default_factory=dict)
    answer_basis: dict[str, Any] = field(default_factory=dict)
    suffix: str = ""
    # Q12 (09 9): search traces of the router wrapper, evaluate judgements and re-searches
    search_trace: list[dict[str, Any]] = field(default_factory=list)
    evaluations: list[dict[str, Any]] = field(default_factory=list)
    research: list[dict[str, Any]] = field(default_factory=list)
    reason_hint: str | None = None
    recompose: bool = False
    deleted: list[dict[str, Any]] = field(default_factory=list)
    compose_attempts: int = 0
    end_emitted: bool = False
    review_ids: list[str] = field(default_factory=list)
    compare_results: list[dict[str, Any]] = field(default_factory=list)  # Q13 compare_versions
    # Q14 (09 11): which guard blocked (`input` / `output`) and the memory turn the query read
    guard_blocked: str | None = None
    memory_turn: dict[str, Any] | None = None

    @property
    def include_draft(self) -> bool:
        return bool(((self.plan or {}).get("filters") or {}).get("include_draft"))

    @property
    def question_type(self) -> str:
        return str((self.plan or {}).get("question_type") or "clause_search")

    def stage(self, node: str, status: str, **extra: Any) -> None:
        self.emit({"type": "stage", "node": node, "status": status, **extra})

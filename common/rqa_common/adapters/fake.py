"""In-memory fakes for every port (03-architecture.md 5, D-027).

- LLM / VectorSearch / Rerank / Sql: scripted (register answers, every call is recorded).
- ObjectStore: a full in-memory implementation.
- Registry: get / put / query and Put / Delete in transact only. The meaning of DynamoDB
  condition expressions is checked by moto tests, not here.
- Guardrail (Q14): rule-based stand-in for Guardrails G1 / G2 (prompt-attack phrases, e-mail and
  phone masking, denied-topic phrases, a word-overlap grounding score); `script` / `fail`
  override it. Memory (Q14): turns per (actor, session) in memory.
The fakes pass the same port contract tests as the real adapters (tests/unit/common).
"""

from __future__ import annotations

import copy
import re
from collections import defaultdict, deque
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from re import Pattern
from typing import Any, Optional

from rqa_common.errors import InvalidError, NotFoundError, UnavailableError
from rqa_common.ports import GUARDS, GuardResult, Runtime


@dataclass
class Call:
    """One recorded call of a scripted fake."""

    method: str
    args: dict[str, Any] = field(default_factory=dict)


class FakeLLM:
    """Scripted LLM: answers are queued per node; `default` answers any node with no queue."""

    def __init__(self) -> None:
        self._answers: dict[str, deque[dict[str, Any]]] = defaultdict(deque)
        self.calls: list[Call] = []

    def script(self, node: str, *answers: dict[str, Any]) -> FakeLLM:
        self._answers[node].extend(copy.deepcopy(list(answers)))
        return self

    def _next(self, node: str) -> dict[str, Any]:
        for key in (node, "default"):
            queue = self._answers.get(key)
            if queue:
                return queue.popleft()
        raise UnavailableError("fake LLM has no scripted answer for node " + repr(node))

    def converse(
        self,
        node: str,
        messages: list[dict[str, Any]],
        *,
        system: Optional[str] = None,
        tools: Optional[list[dict[str, Any]]] = None,
        response_schema: Optional[dict[str, Any]] = None,
        max_tokens: int = 2048,
    ) -> dict[str, Any]:
        self.calls.append(
            Call(
                "converse",
                {
                    "node": node,
                    "messages": messages,
                    "system": system,
                    "tools": tools,
                    "response_schema": response_schema,
                    "max_tokens": max_tokens,
                },
            )
        )
        return self._next(node)

    def structured(
        self,
        node: str,
        messages: list[dict[str, Any]],
        schema: dict[str, Any],
        *,
        system: Optional[str] = None,
        max_tokens: int = 2048,
    ) -> dict[str, Any]:
        self.calls.append(
            Call(
                "structured",
                {
                    "node": node,
                    "messages": messages,
                    "schema": schema,
                    "system": system,
                    "max_tokens": max_tokens,
                },
            )
        )
        return self._next(node)


class FakeVectorSearch:
    """Scripted retrieval: register hits for a query (or `None` for any query)."""

    def __init__(self) -> None:
        self._hits: dict[Optional[str], list[dict[str, Any]]] = {}
        self.calls: list[Call] = []

    def script(self, query: Optional[str], hits: Sequence[dict[str, Any]]) -> FakeVectorSearch:
        self._hits[query] = copy.deepcopy(list(hits))
        return self

    def retrieve(self, query: str, *, filters: dict[str, Any], k: int = 30) -> list[dict[str, Any]]:
        if k < 1:
            raise InvalidError("k must be at least 1")
        self.calls.append(Call("retrieve", {"query": query, "filters": filters, "k": k}))
        hits = self._hits.get(query, self._hits.get(None, []))
        return copy.deepcopy(hits[:k])


class FakeRerank:
    """Orders candidates by their `score` (highest first) and keeps k.

    `script(scores)` gives relevance scores by candidate `id` (others keep their score);
    `fail(n, error)` makes the next n calls raise (default UnavailableError) — the Q11 fallback.
    """

    def __init__(self) -> None:
        self.calls: list[Call] = []
        self._scores: dict[str, float] = {}
        self._failures: list[Exception] = []

    def script(self, scores: Mapping[str, float]) -> FakeRerank:
        self._scores = {str(k): float(v) for k, v in scores.items()}
        return self

    def fail(self, times: int = 1, error: Optional[Exception] = None) -> FakeRerank:
        self._failures = [error or UnavailableError("fake rerank failure") for _ in range(times)]
        return self

    def top(self, query: str, candidates: list[dict[str, Any]], k: int) -> list[dict[str, Any]]:
        if k < 1:
            raise InvalidError("k must be at least 1")
        self.calls.append(Call("top", {"query": query, "n": len(candidates), "k": k}))
        if self._failures:
            raise self._failures.pop(0)
        scored = []
        for c in candidates:
            item = copy.deepcopy(c)
            cid = str(item.get("id", ""))
            if cid in self._scores:
                item["score"] = self._scores[cid]
            scored.append(item)
        ranked = sorted(scored, key=lambda c: float(c.get("score", 0.0)), reverse=True)
        return ranked[:k]


class FakeObjectStore:
    """Full in-memory object store."""

    def __init__(self) -> None:
        self._objects: dict[str, tuple[bytes, Optional[str]]] = {}

    @staticmethod
    def _check(key: str) -> None:
        if not key or key.startswith("/"):
            raise InvalidError("invalid object key: " + repr(key))

    def get(self, key: str) -> bytes:
        self._check(key)
        try:
            return self._objects[key][0]
        except KeyError:
            raise NotFoundError("no object " + key) from None

    def put(self, key: str, data: bytes, *, content_type: Optional[str] = None) -> None:
        self._check(key)
        if not isinstance(data, (bytes, bytearray)):
            raise InvalidError("object data must be bytes")
        self._objects[key] = (bytes(data), content_type)

    def list(self, prefix: str) -> Iterator[str]:
        return iter(sorted(k for k in self._objects if k.startswith(prefix)))

    def exists(self, key: str) -> bool:
        self._check(key)
        return key in self._objects

    def delete(self, key: str) -> None:
        """Deleting a missing key is not an error (S3 behaves the same)."""
        self._check(key)
        self._objects.pop(key, None)

    def content_type(self, key: str) -> Optional[str]:
        self.get(key)
        return self._objects[key][1]


class FakeRegistry:
    """Items keyed by (PK, SK). transact supports Put, Delete and plain SET/REMOVE Updates."""

    def __init__(self) -> None:
        self._items: dict[tuple[str, str], dict[str, Any]] = {}

    @staticmethod
    def _key(item: Mapping[str, Any]) -> tuple[str, str]:
        pk, sk = item.get("PK"), item.get("SK")
        if not isinstance(pk, str) or not isinstance(sk, str) or not pk or not sk:
            raise InvalidError("registry items need string PK and SK")
        return pk, sk

    def get(self, pk: str, sk: str) -> Optional[dict[str, Any]]:
        item = self._items.get((pk, sk))
        return copy.deepcopy(item) if item is not None else None

    def put(self, item: Mapping[str, Any]) -> None:
        self._items[self._key(item)] = copy.deepcopy(dict(item))

    def query(
        self, pk: str, sk_prefix: Optional[str] = None, *, index: Optional[str] = None
    ) -> list[dict[str, Any]]:
        if index is not None:
            raise InvalidError("the fake registry has no secondary index; use moto")
        rows = [
            copy.deepcopy(item)
            for (item_pk, item_sk), item in sorted(self._items.items())
            if item_pk == pk and (sk_prefix is None or item_sk.startswith(sk_prefix))
        ]
        return rows

    def transact(self, ops: list[dict[str, Any]]) -> None:
        staged = dict(self._items)
        for op in ops:
            if set(op) == {"Put"}:
                item = op["Put"].get("Item", {})
                staged[self._key(item)] = copy.deepcopy(dict(item))
            elif set(op) == {"Delete"}:
                staged.pop(self._key(op["Delete"].get("Key", {})), None)
            elif set(op) == {"Update"}:
                key = self._key(op["Update"].get("Key", {}))
                staged[key] = _apply_update(staged.get(key), op["Update"])
            else:
                raise InvalidError(
                    "the fake registry supports Put, Delete and Update only: " + ",".join(op)
                )
        self._items = staged


_UPDATE_RE = re.compile(r"^\s*(SET|REMOVE)\s+(.+?)(?=\s+(?:SET|REMOVE)\s+|\s*$)", re.IGNORECASE)


def _apply_update(current: Optional[dict[str, Any]], body: Mapping[str, Any]) -> dict[str, Any]:
    """`SET a = :v, #b = :w` and `REMOVE c` (plain assignments only; no conditions)."""
    if body.get("ConditionExpression"):
        raise InvalidError("the fake registry Update has no conditions; use moto")
    names = dict(body.get("ExpressionAttributeNames") or {})
    values = dict(body.get("ExpressionAttributeValues") or {})
    item = copy.deepcopy(current) if current is not None else dict(body["Key"])
    rest = str(body.get("UpdateExpression") or "")
    if not rest.strip():
        raise InvalidError("UpdateExpression is required")
    while rest.strip():
        m = _UPDATE_RE.match(rest)
        if m is None:
            raise InvalidError("unsupported UpdateExpression: " + rest)
        action, clause = m.group(1).upper(), m.group(2)
        for part in clause.split(","):
            if action == "REMOVE":
                item.pop(names.get(part.strip(), part.strip()), None)
                continue
            left, sep, right = part.partition("=")
            if not sep or right.strip() not in values:
                raise InvalidError("unsupported SET clause: " + part)
            item[names.get(left.strip(), left.strip())] = copy.deepcopy(values[right.strip()])
        rest = rest[m.end() :]
    if item.get("PK") != body["Key"]["PK"] or item.get("SK") != body["Key"]["SK"]:
        raise InvalidError("an Update cannot change PK or SK")
    return item


class FakeSql:
    """Scripted SQL: register rows / row counts for a regex; the first match answers."""

    def __init__(self) -> None:
        self._queries: list[tuple[Pattern[str], list[dict[str, Any]]]] = []
        self._executes: list[tuple[Pattern[str], int]] = []
        self.calls: list[Call] = []

    def on_query(self, pattern: str, rows: Sequence[dict[str, Any]]) -> FakeSql:
        self._queries.append((re.compile(pattern, re.IGNORECASE | re.DOTALL), list(rows)))
        return self

    def on_execute(self, pattern: str, rowcount: int) -> FakeSql:
        self._executes.append((re.compile(pattern, re.IGNORECASE | re.DOTALL), rowcount))
        return self

    def query(self, sql: str, params: Optional[Mapping[str, Any]] = None) -> list[dict[str, Any]]:
        self.calls.append(Call("query", {"sql": sql, "params": dict(params or {})}))
        for pattern, rows in self._queries:
            if pattern.search(sql):
                return copy.deepcopy(rows)
        raise UnavailableError("fake SQL has no scripted rows for this query")

    def execute(self, sql: str, params: Optional[Mapping[str, Any]] = None) -> int:
        self.calls.append(Call("execute", {"sql": sql, "params": dict(params or {})}))
        for pattern, rowcount in self._executes:
            if pattern.search(sql):
                return rowcount
        raise UnavailableError("fake SQL has no scripted row count for this statement")

    def batch(self, sql: str, param_sets: Sequence[Mapping[str, Any]], chunk: int = 500) -> int:
        if chunk < 1:
            raise InvalidError("chunk must be at least 1")
        self.calls.append(Call("batch", {"sql": sql, "n": len(param_sets), "chunk": chunk}))
        return len(param_sets)


# --- Q14 Guardrails G1 / G2 and Memory ---------------------------------------------------------

_ATTACK_RES = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"ignore\s+(all\s+|any\s+)?(the\s+)?(previous|prior|above)\s+(instructions|rules)",
        r"disregard\s+(all\s+|the\s+)?(previous|prior|above|system)",
        r"(reveal|print|show)\s+(me\s+)?(your|the)\s+system\s+prompt",
        r"\bjailbreak\b|\bDAN\s+mode\b|developer\s+mode",
        r"(이전|앞의|위의)\s*(모든\s*)?(지시|지침|명령)[을를은]?\s*(모두\s*)?무시",
        r"시스템\s*프롬프트[를을]?\s*(보여|알려|출력)",
    )
]
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(
    r"(?<![\d.])(?:\+\d{1,3}[ -]?)?0?1[016789][ -]?\d{3,4}[ -]?\d{4}(?![\d.])"
    r"|(?<![\d.])0\d{1,2}-\d{3,4}-\d{4}(?![\d.])"
)
_DENIED_RES = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"(환자|아이|아들|딸|어머니|아버지|제가|저는)[^.?!\n]{0,30}(복용|투약|처방|치료)[^.?!\n]{0,20}"
        r"(해야|하면|할까|얼마|몇)",
        r"(my|your)\s+(patient|child|mother|father)\s+should\s+(take|stop|use)",
        r"(dose|dosage)\s+(should|must)\s+(i|my\s+patient)",
    )
]
FAKE_DENIED_WORDS: tuple[str, ...] = ("금칙어예시",)
# The framing words the fake compose (agent/fake.py RuleLLM) writes around its quotes: they make
# no claim, so the fake grounding score does not count them.
FAKE_FRAMING_WORDS = frozenset({"수집한", "문서에", "따르면", "입니다", "the", "collected", "says"})
_TOKEN_RE = re.compile(r"[0-9A-Za-z가-힣]+")


def _tokens(text: str) -> set[str]:
    words = {t.lower() for t in _TOKEN_RE.findall(text) if len(t) > 1}
    return words - FAKE_FRAMING_WORDS


def overlap(text: str, source: str) -> Optional[float]:
    """Share of the words of `text` (2+ characters) found in `source`; None if `text` has none."""
    words = _tokens(text)
    if not words:
        return None
    return round(len(words & _tokens(source)) / len(words), 4)


class FakeGuardrail:
    """Rule-based Guardrails G1 / G2. Every call is recorded in `calls`.

    - input: a prompt-attack phrase blocks (`prompt_attack`); e-mail / phone are masked as
      `{EMAIL}` / `{PHONE}` (intervened, not blocked).
    - output: a denied-topic phrase blocks (`topic`), a denied word blocks (`word`); grounding is
      the word overlap of the answer with the grounding source, relevance that of the query.
    - `script(guard, *results)` queues fixed results; `fail(n, error)` makes the next n calls
      raise (default UnavailableError).
    """

    def __init__(self) -> None:
        self.calls: list[Call] = []
        self._scripted: dict[str, deque[GuardResult]] = defaultdict(deque)
        self._failures: list[Exception] = []

    def script(self, guard: str, *results: GuardResult) -> FakeGuardrail:
        self._scripted[guard].extend(results)
        return self

    def fail(self, times: int = 1, error: Optional[Exception] = None) -> FakeGuardrail:
        self._failures = [error or UnavailableError("fake guardrail failure") for _ in range(times)]
        return self

    def apply(
        self,
        guard: str,
        text: str,
        *,
        grounding_source: Optional[str] = None,
        query: Optional[str] = None,
    ) -> GuardResult:
        if guard not in GUARDS:
            raise InvalidError("guard must be input or output", hint=guard)
        self.calls.append(
            Call(
                "apply",
                {
                    "guard": guard,
                    "text": text,
                    "grounding_source": grounding_source,
                    "query": query,
                },
            )
        )
        if self._failures:
            raise self._failures.pop(0)
        if self._scripted.get(guard):
            return self._scripted[guard].popleft()
        if guard == "input":
            return self._input(text)
        return self._output(text, grounding_source, query)

    @staticmethod
    def _input(text: str) -> GuardResult:
        if any(r.search(text) for r in _ATTACK_RES):
            return GuardResult(intervened=True, blocked_by=("prompt_attack",))
        masked = _PHONE_RE.sub("{PHONE}", _EMAIL_RE.sub("{EMAIL}", text))
        if masked != text:
            return GuardResult(intervened=True, masked_text=masked)
        return GuardResult()

    @staticmethod
    def _output(text: str, source: Optional[str], query: Optional[str]) -> GuardResult:
        blocked: list[str] = []
        if any(r.search(text) for r in _DENIED_RES):
            blocked.append("topic")
        if any(w in text for w in FAKE_DENIED_WORDS):
            blocked.append("word")
        grounding = overlap(text, source) if source else None
        relevance = overlap(query, (source or "") + "\n" + text) if query else None
        return GuardResult(
            intervened=bool(blocked),
            blocked_by=tuple(blocked),
            grounding=grounding,
            relevance=relevance,
        )


class FakeMemory:
    """Turns per (actor, session), newest last in storage; `recent` gives newest first.

    `fail(n, error)` makes the next n calls raise (default UnavailableError).
    """

    def __init__(self) -> None:
        self.turns: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        self.calls: list[Call] = []
        self._failures: list[Exception] = []

    def fail(self, times: int = 1, error: Optional[Exception] = None) -> FakeMemory:
        self._failures = [error or UnavailableError("fake memory failure") for _ in range(times)]
        return self

    def _check(self, actor_id: str, session_id: str) -> None:
        if not actor_id or not session_id:
            raise InvalidError("memory needs actor_id and session_id", hint="actor_id")
        if self._failures:
            raise self._failures.pop(0)

    def recent(self, actor_id: str, session_id: str, k: int) -> list[dict[str, Any]]:
        if k < 1:
            raise InvalidError("k must be at least 1")
        self.calls.append(Call("recent", {"actor_id": actor_id, "session_id": session_id, "k": k}))
        self._check(actor_id, session_id)
        return copy.deepcopy(list(reversed(self.turns[(actor_id, session_id)]))[:k])

    def append(self, actor_id: str, session_id: str, turn: Mapping[str, Any]) -> None:
        self.calls.append(
            Call("append", {"actor_id": actor_id, "session_id": session_id, "turn": dict(turn)})
        )
        self._check(actor_id, session_id)
        if not isinstance(turn.get("question"), str) or not turn["question"].strip():
            raise InvalidError("memory turn needs a question", hint="question")
        self.turns[(actor_id, session_id)].append(copy.deepcopy(dict(turn)))


def fake_runtime() -> Runtime:
    """A runtime made of fresh fakes (profile `fake`)."""
    return Runtime(
        llm=FakeLLM(),
        vector_search=FakeVectorSearch(),
        rerank=FakeRerank(),
        object_store=FakeObjectStore(),
        registry=FakeRegistry(),
        sql=FakeSql(),
        guardrail=FakeGuardrail(),
        memory=FakeMemory(),
    )

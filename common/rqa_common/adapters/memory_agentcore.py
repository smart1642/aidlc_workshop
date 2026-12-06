"""`Memory` port on AgentCore Memory events (09-retrieval-agent.md 11.2, Q14, D-084 · D-143).

- Memory ID from `RQA_MEMORY_ID` (CDK fills it). actorId = Cognito `sub`, sessionId = the web
  `session_id`; both are passed in by the agent, which reads `sub` only from the verified token.
- One event per turn: a `conversational` USER block with the question (already masked by
  Guardrails G1) and a `json` block `{kind: "rqa_turn", meta: {...}}` with the structured values
  (cited `clause_ver_id`, `as_of`, `filters`, `question_type`). The answer text is never sent.
- `recent(k)` lists the session's events (payloads included) and gives back the turns written by
  `append`, newest first. Events without an `rqa_turn` block are skipped.
- No retries in the client (`max_attempts = 1`), read timeout `memory.timeout_s`. AWS errors
  become rqa errors (`from_boto`); the agent decides what a failure means. The request shape and
  the extraction of mixed payloads are checked at the first deploy (HANDOFF H-136).
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from typing import Any, Callable, Optional

from rqa_common.config import settings
from rqa_common.errors import InvalidError, from_boto

TURN_KIND = "rqa_turn"
MAX_QUESTION_CHARS = 2000


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def event_payload(turn: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The CreateEvent payload of one turn (question + structured values only)."""
    question = turn.get("question")
    if not isinstance(question, str) or not question.strip():
        raise InvalidError("memory turn needs a question", hint="question")
    meta = turn.get("meta") or {}
    if not isinstance(meta, Mapping):
        raise InvalidError("memory turn meta must be an object", hint="meta")
    return [
        {
            "conversational": {
                "content": {"text": question[:MAX_QUESTION_CHARS]},
                "role": "USER",
            }
        },
        {"json": {"content": {"kind": TURN_KIND, "meta": dict(meta)}}},
    ]


def turn_from_event(event: Mapping[str, Any]) -> Optional[dict[str, Any]]:
    """The turn written by `append`, or None for an event of another shape."""
    question: Optional[str] = None
    meta: Optional[dict[str, Any]] = None
    for block in event.get("payload") or []:
        conv = block.get("conversational") if isinstance(block, Mapping) else None
        if isinstance(conv, Mapping) and conv.get("role") == "USER":
            text = (conv.get("content") or {}).get("text")
            if isinstance(text, str):
                question = text
        data = block.get("json") if isinstance(block, Mapping) else None
        content = data.get("content") if isinstance(data, Mapping) else None
        if isinstance(content, Mapping) and content.get("kind") == TURN_KIND:
            got = content.get("meta")
            meta = dict(got) if isinstance(got, Mapping) else {}
    if question is None or meta is None:
        return None
    return {"question": question, "meta": meta}


def _stamp(event: Mapping[str, Any]) -> float:
    value = event.get("eventTimestamp")
    if isinstance(value, dt.datetime):
        return value.timestamp()
    if isinstance(value, (int, float)):
        return float(value)
    return 0.0


class AgentCoreMemory:
    """Built by `runtime("aws")`; the memory ID and client are needed only on a call."""

    def __init__(
        self,
        memory_id: Optional[str] = None,
        region: Optional[str] = None,
        client: Any = None,
        now: Callable[[], dt.datetime] = _now,
    ) -> None:
        self.memory_id = memory_id
        self.region = region
        self._client = client
        self._now = now

    def _get_client(self) -> Any:
        if self._client is None:  # pragma: no cover - boto3
            import boto3
            from botocore.config import Config

            from rqa_common.config import thresholds

            config = Config(
                retries={"max_attempts": 1, "mode": "standard"},
                read_timeout=max(1, int(thresholds().get_float("memory.timeout_s"))),
                connect_timeout=2,
            )
            self._client = boto3.client(
                "bedrock-agentcore", region_name=self.region or settings().region, config=config
            )
        return self._client

    def _id(self) -> str:
        return self.memory_id or settings().memory_id  # ConfigError when unset

    @staticmethod
    def _check(actor_id: str, session_id: str) -> None:
        if not actor_id or not session_id:
            raise InvalidError("memory needs actor_id and session_id", hint="actor_id")

    def recent(self, actor_id: str, session_id: str, k: int) -> list[dict[str, Any]]:
        if k < 1:
            raise InvalidError("k must be at least 1")
        self._check(actor_id, session_id)
        memory_id = self._id()
        try:
            response = self._get_client().list_events(
                memoryId=memory_id,
                actorId=actor_id,
                sessionId=session_id,
                includePayloads=True,
                maxResults=min(100, k * 4),
            )
        except Exception as e:
            raise from_boto(e) from e
        events = sorted(response.get("events") or [], key=_stamp, reverse=True)
        out: list[dict[str, Any]] = []
        for event in events:
            turn = turn_from_event(event)
            if turn is not None:
                out.append(turn)
            if len(out) >= k:
                break
        return out

    def append(self, actor_id: str, session_id: str, turn: Mapping[str, Any]) -> None:
        self._check(actor_id, session_id)
        payload = event_payload(turn)
        memory_id = self._id()
        try:
            self._get_client().create_event(
                memoryId=memory_id,
                actorId=actor_id,
                sessionId=session_id,
                eventTimestamp=self._now(),
                payload=payload,
            )
        except Exception as e:
            raise from_boto(e) from e

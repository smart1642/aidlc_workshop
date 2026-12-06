"""Web request / response models (11-web.md 3, 05-contracts.md 9.1). Contract models live in
`rqa_common.schemas`; SSE event bodies are relayed as they are (contracts/sse_events.schema.json).

Validation failures become HTTP 400 INVALID with the field name in `detail` (`first_field`).
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from rqa_common.errors import InvalidError

QUESTION_MAX = 2000
UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE
)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def check_session_id(value: str) -> str:
    if not isinstance(value, str) or not UUID_RE.match(value):
        raise InvalidError("session_id must be a UUID", hint="session_id")
    return value


class ChatRequest(BaseModel):
    """`POST /api/chat` body. `kb = compare` is 400 until R07 (D-059)."""

    model_config = ConfigDict(extra="ignore")

    question: str
    session_id: str
    as_of: str | None = None
    kb: Literal["main"] | None = None

    @field_validator("question")
    @classmethod
    def _question(cls, v: str) -> str:
        v = v.strip()
        if not 1 <= len(v) <= QUESTION_MAX:
            raise ValueError("question must be 1..2000 characters after trimming")
        return v

    @field_validator("session_id")
    @classmethod
    def _session(cls, v: str) -> str:
        if not UUID_RE.match(v):
            raise ValueError("session_id must be a UUID with hyphens")
        return v

    @field_validator("as_of")
    @classmethod
    def _as_of(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not DATE_RE.match(v):
            raise ValueError("as_of must be YYYY-MM-DD")
        date.fromisoformat(v)  # ValueError on an impossible date; future dates are fine
        return v

    def runtime_body(self, query_id: str) -> dict[str, Any]:
        """Runtime request body `{question, session_id, as_of?, kb?, query_id}` (9.3)."""
        body: dict[str, Any] = {"question": self.question, "session_id": self.session_id}
        if self.as_of is not None:
            body["as_of"] = self.as_of
        if self.kb is not None:
            body["kb"] = self.kb
        body["query_id"] = query_id
        return body


def first_field(e: ValidationError) -> str:
    for err in e.errors():
        loc = [str(p) for p in err.get("loc", ())]
        if loc:
            return ".".join(loc)
    return "body"


def parse_chat(raw: Any) -> ChatRequest:
    """JSON body -> ChatRequest, or InvalidError(hint = field)."""
    if not isinstance(raw, dict):
        raise InvalidError("body must be a JSON object", hint="body")
    try:
        return ChatRequest.model_validate(raw)
    except ValidationError as e:
        raise InvalidError("invalid chat request", hint=first_field(e)) from e


class Health(BaseModel):
    ok: bool = True
    version: str


class Me(BaseModel):
    sub: str
    username: str
    groups: list[str]
    rqa_role: str
    collected_at: str | None = None


class Stopped(BaseModel):
    stopped: bool = True


class DevToken(BaseModel):
    access_token: str
    token_type: str = "Bearer"  # noqa: S105 - the OAuth token type
    expires_in: int = Field(default=1800)

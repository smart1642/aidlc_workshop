"""Review queue reads and decisions (11-web.md 9 #4 · 10, 04-data-model.md 4.2 · 4.3, WB-12).

Account `rqa/aurora-app`: SELECT on `review`, INSERT on `review.decision` only (0009). The web
never writes `review.item`, kg or the registry (D-078): a decision is one more `review.decision`
row. "틀림" is recorded as `reject`, which closes the item; nothing is deleted.

- `list_items(sql, kind, state, page)`: `GET /api/reviews?kind=&state=` — newest first.
  `state`: `open` (default; no approve / reject yet), `closed`, `all`. Unknown `kind` values are
  listed as they are (D-074); a `kind` filter only has to look like a kind name.
- `decide(sql, item_id, body, sub)`: `POST /api/reviews/{id}/decision` — 404 for an unknown
  item, then INSERT. `user_sub` comes from the verified token only (GR-33).
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from rqa_common.errors import InvalidError, NotFoundError
from rqa_web.paging import Page
from rqa_web.services.values import json_object

ITEM_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
KIND_RE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
STATES = ("open", "closed", "all")
CLOSING = ("approve", "reject")
MEMO_MAX = 2000
PR_URL_PREFIX = "https://github.com/"
PR_URL_MAX = 300

LIST_SQL = """SELECT ri.id, ri.kind, ri.doc_id, ri.version_id, ri.clause_ver_id, ri.reason,
  ri.evidence, ri.run_id, ri.source_url, ri.confidence, ri.impact, ri.payload, ri.created_at,
  d.decision, d.memo, d.pr_url, d.ts AS decided_at,
  (SELECT count(*) FROM review.decision n WHERE n.item_id = ri.id) AS n_decisions
FROM review.item ri
LEFT JOIN LATERAL (
  SELECT rd.decision, rd.memo, rd.pr_url, rd.ts FROM review.decision rd
  WHERE rd.item_id = ri.id AND rd.decision IN ('approve', 'reject')
  ORDER BY rd.ts DESC LIMIT 1
) d ON true
WHERE (:kind = '' OR ri.kind = :kind)
  AND (:state = 'all' OR (:state = 'open') = (d.decision IS NULL))
ORDER BY ri.created_at DESC, ri.id
LIMIT :n OFFSET :o"""
EXISTS_SQL = "SELECT 1 AS one FROM review.item WHERE id = :id"
INSERT_SQL = (
    "INSERT INTO review.decision (item_id, decision, memo, pr_url, user_sub)"
    " VALUES (:item_id, :decision, :memo, :pr_url, :user_sub)"
)


def check_pr_url(value: str | None) -> str | None:
    """`https://github.com/...` only (11-web.md 9.1), no spaces, at most 300 characters."""
    if value is None or value == "":
        return None
    if (
        not value.startswith(PR_URL_PREFIX)
        or len(value) > PR_URL_MAX
        or any(c.isspace() for c in value)
    ):
        raise ValueError("pr_url must start with " + PR_URL_PREFIX)
    return value


class DecisionBody(BaseModel):
    """`{"decision": "approve" | "reject" | "memo", "memo"?, "pr_url"?}`."""

    model_config = ConfigDict(extra="ignore")

    decision: Literal["approve", "reject", "memo"]
    memo: str | None = Field(default=None, max_length=MEMO_MAX)
    pr_url: str | None = None

    @field_validator("pr_url")
    @classmethod
    def _pr_url(cls, value: str | None) -> str | None:
        return check_pr_url(value)

    @field_validator("memo")
    @classmethod
    def _memo(cls, value: str | None) -> str | None:
        text = (value or "").strip()
        return text or None


def check_kind(kind: str | None) -> str:
    if kind and not KIND_RE.match(kind):
        raise InvalidError("kind is not a kind name", hint="kind")
    return kind or ""


def check_state(state: str | None) -> str:
    value = state or "open"
    if value not in STATES:
        raise InvalidError("state is open, closed or all", hint="state")
    return value


def _item(row: dict[str, Any]) -> dict[str, Any]:
    decision = row.get("decision")
    return {
        "id": str(row["id"]),
        "kind": str(row["kind"]),
        "target": {
            "doc_id": row.get("doc_id"),
            "version_id": row.get("version_id"),
            "clause_ver_id": row.get("clause_ver_id"),
        },
        "reason": row.get("reason"),
        "evidence": row.get("evidence"),
        "run_id": row.get("run_id"),
        "source_url": row.get("source_url"),
        "confidence": row.get("confidence"),
        "impact": row.get("impact"),
        "payload": json_object(row.get("payload")),
        "created_at": row.get("created_at"),
        "state": "open" if decision is None else "closed",
        "decision": None
        if decision is None
        else {
            "decision": decision,
            "memo": row.get("memo"),
            "pr_url": row.get("pr_url"),
            "ts": row.get("decided_at"),
        },
        "n_decisions": int(row.get("n_decisions") or 0),
    }


def list_items(sql: Any, kind: str | None, state: str | None, page: Page) -> dict[str, Any]:
    rows = sql.query(
        LIST_SQL,
        {"kind": check_kind(kind), "state": check_state(state), "n": page.fetch, "o": page.offset},
    )
    return page.result([_item(r) for r in rows])


def decide(sql: Any, item_id: str, body: DecisionBody, sub: str) -> dict[str, Any]:
    if not ITEM_ID_RE.match(item_id):
        raise InvalidError("bad review item id", hint="id")
    if not sql.query(EXISTS_SQL, {"id": item_id}):
        raise NotFoundError("no such review item")
    sql.execute(
        INSERT_SQL,
        {
            "item_id": item_id,
            "decision": body.decision,
            "memo": body.memo,
            "pr_url": body.pr_url,
            "user_sub": sub,
        },
    )
    return {
        "recorded": True,
        "item_id": item_id,
        "decision": body.decision,
        "closes": body.decision in CLOSING,
    }

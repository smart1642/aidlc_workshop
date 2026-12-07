"""Shared pieces of the tool implementations (05-contracts.md 8.1, 09-retrieval-agent.md 2.2 · 3).

- `ToolDeps`: the ports a tool needs (readonly `Sql`, `VectorSearch`, Q11 `Rerank`) and the
  clock. The tools are plain functions over these, so the in-process wrapper (P06), the Lambda
  handler and FastMCP (Q13) call the same code.
- `as_of_arg`: the `as_of` argument -> (date, given?). A wrong date is INVALID; a future date is
  accepted (versions not in force yet).
- `common_where`: the forced filter of 2.2 as fixed SQL with named parameters. The LLM can never
  switch it off: only the values `doc_status`, `as_of`, `agency`, `doc_id` come from arguments.
- `clause_out`: a `meta.clause` row -> contract fields (dates as strings with the sentinels).
- `props_of`: a jsonb value read through psycopg (dict) or the Data API (JSON text).
Q13 adds two optional ports: `registry` (DynamoDB, `list_sources` · `get_revision_history`) and
`presence` (the `kg/presence.json` dict through `kg.presence.PresenceCache`, the graph tools).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from rqa_common.dates import today_kst
from rqa_common.errors import InvalidError
from rqa_common.ids import ymd_int, ymd_str
from rqa_common.ports import Registry, Rerank, Sql, VectorSearch

TOOL_SCHEMA_VERSION = "1.1"
SEARCH_SCHEMA_VERSION = (
    "1.2"  # search_clauses output since Q11 (rerank_fallback, match, dup_members)
)
FINAL = "final"
DRAFT = "draft"
TIME_QUERY_WINDOWS = ("closed", "open")
COLLECTION_BASIS = "collection"

# meta.clause columns every tool reads (dates as text so the Data API and psycopg agree).
CLAUSE_COLUMNS = """mc.clause_ver_id, mc.clause_key, mc.doc_id, mc.version_id, mc.source,
       mc.version_label, mc.valid_from, mc.valid_to, mc.doc_status, mc.version_basis,
       mc.window_state, mc.text_sha, mc.file_sha, mc.number, mc.source_url, mc.trust,
       to_char(mc.published_at, 'YYYY-MM-DD') AS published_at,
       to_char(mc.effective_override, 'YYYY-MM-DD') AS effective_override,
       to_jsonb(mc.section_path) AS section_path"""


@dataclass
class ToolDeps:
    """Ports of the tools. `sql` reads with the readonly account (rqa/aurora-readonly).
    `rerank` (Q11) is optional: without it the rerank step passes the KB order through."""

    sql: Sql
    kb: VectorSearch | None = None
    today: Callable[[], date] = field(default=today_kst)
    rerank: Rerank | None = None
    registry: Registry | None = None  # Q13: registry reads of the search tools (optional)
    presence: Callable[[], dict[str, Any] | None] | None = None  # Q13: kg/presence.json


def as_of_arg(value: Any, today: date) -> tuple[date, bool]:
    """(`as_of` as a date, whether the caller gave it). Missing -> today (KST)."""
    if value is None or value == "":
        return today, False
    if not isinstance(value, str):
        raise InvalidError("as_of must be a YYYY-MM-DD string", hint="as_of")
    n = ymd_int(value)  # InvalidError on a malformed or impossible date
    if n is None:  # pragma: no cover - ymd_int returns None only for None
        raise InvalidError("as_of is required", hint="as_of")
    return date(n // 10000, n // 100 % 100, n % 100), True


def offset_arg(value: Any) -> int:
    if value is None:
        return 0
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise InvalidError("offset must be a non-negative integer", hint="offset")
    return value


def statuses(include_draft: bool) -> list[str]:
    return [FINAL, DRAFT] if include_draft else [FINAL]


def common_where(
    *,
    include_draft: bool,
    time_query: bool,
    agencies: Sequence[str] | None = None,
    doc_id: str | None = None,
) -> str:
    """WHERE body over `mc` (meta.clause) with parameters :statuses, :as_of, :agencies, :doc_id."""
    parts = [
        "mc.doc_status = ANY(:statuses::text[])",
        "mc.valid_from <= :as_of",
        "mc.valid_to > :as_of",
    ]
    if time_query:
        parts.append("mc.version_basis <> 'collection'")
        parts.append("mc.window_state IN ('closed', 'open')")
    if doc_id:
        parts.append("mc.doc_id = :doc_id")
    elif agencies:
        parts.append("mc.source = ANY(:agencies::text[])")
    return "\n  AND ".join(parts)


def where_params(
    *,
    include_draft: bool,
    as_of: date,
    agencies: Sequence[str] | None = None,
    doc_id: str | None = None,
) -> dict[str, Any]:
    params: dict[str, Any] = {"statuses": statuses(include_draft), "as_of": ymd_int(as_of)}
    if doc_id:
        params["doc_id"] = doc_id
    elif agencies:
        params["agencies"] = list(agencies)
    return params


def date_text(value: Any) -> str | None:
    """YYYYMMDD int (or a date / string) -> `YYYY-MM-DD`; None stays None."""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise InvalidError("bad date value")
    if isinstance(value, int):
        return ymd_str(value)
    if isinstance(value, date):
        return value.isoformat()
    text = str(value)
    if text.isdigit() and len(text) == 8:
        return ymd_str(int(text))
    return text[:10]


def json_list(value: Any) -> list[str]:
    """A text[] read as jsonb: psycopg gives a list, the Data API a JSON string."""
    if value is None:
        return []
    if isinstance(value, str):
        value = json.loads(value)
    return [str(v) for v in value]


def props_of(value: Any) -> dict[str, Any]:
    """jsonb read through psycopg (dict) or the Data API (JSON text); None -> {}."""
    if value is None:
        return {}
    if isinstance(value, str):
        value = json.loads(value)
    if not isinstance(value, Mapping):
        raise InvalidError("bad jsonb object value")
    return dict(value)


def int_value(value: Any) -> int:
    if isinstance(value, bool):
        raise InvalidError("bad integer value")
    return int(value)


def clause_out(row: Mapping[str, Any]) -> dict[str, Any]:
    """Contract fields of one clause row (search items, get_clause, evidence)."""
    return {
        "clause_ver_id": str(row["clause_ver_id"]),
        "clause_key": str(row["clause_key"]),
        "doc_id": str(row["doc_id"]),
        "agency": str(row["source"]),
        "section_path": json_list(row.get("section_path")),
        "number": row.get("number"),
        "version_id": str(row["version_id"]),
        "version_label": row.get("version_label"),
        "valid_from": date_text(int_value(row["valid_from"])),
        "valid_to": date_text(int_value(row["valid_to"])),
        "published_at": date_text(row.get("published_at")),
        "effective_override": date_text(row.get("effective_override")),
        "doc_status": str(row["doc_status"]),
        "version_basis": str(row["version_basis"]),
        "window_state": str(row["window_state"]),
        "text_sha": str(row["text_sha"]),
        "file_sha": row.get("file_sha"),
        "source_url": row.get("source_url") or "",
        "trust": str(row.get("trust") or "web_official"),
    }

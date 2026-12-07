"""Clause viewer and revision diff reads (11-web.md 9 #2 · #3 · 10, WB-11, D-063 · D-169).

All reads go through `rqa/aurora-app` (SELECT on `meta`). Clause rows come from the tools
implementation (`read_clause` / `get_clause`), so the viewer shows what the agent cites.

- `documents(sql, agency, page)`: `GET /api/documents` — one item per document (newest load
  first) with its versions (`final` and `draft`, newest first) and clause counts.
- `clause_at(sql, key, as_of)`: `GET /api/clauses?key=&as_of=` — the whole `get_clause` output
  (`found` · `clause` · `nearest_prior` · ...; no text window) plus `versions` (the `final`
  versions of that key, for the version chips). `as_of` missing -> today (KST).
- `clause_diff(sql, key, from_ver, to_ver)`: `GET /api/clauses/diff?key=&from=&to=` — word diff
  of the two versions' texts + the `meta.clause_change` row of the pair (`change_class`,
  `summary`, `evidence_*`, `match_method`, `confidence`). A renumbered pair reads the old text
  under `from_key` (Q08, D-128). Neither version found -> 404.
- `word_diff(a, b)`: tokens = runs of non-space and runs of space; `SequenceMatcher` without
  autojunk; adjacent pieces of the same kind are merged. `eq` · `del` · `add` (the SPA draws
  `[-…]` / `[+…]` with colour, 11-web.md 9 #3).
"""

from __future__ import annotations

import difflib
import re
from typing import Any

from rqa_common import ids
from rqa_common.errors import InvalidError, NotFoundError
from rqa_web.paging import Page
from tools.common import ToolDeps, date_text
from tools.search.impl import get_clause, read_clause

KEY_MAX_CHARS = 512
TOKEN_RE = re.compile(r"\S+|\s+")
OP_EQ, OP_DEL, OP_ADD = "eq", "del", "add"

DOCS_SQL = (
    "SELECT mc.source, mc.doc_id, max(mc.updated_at) AS loaded_at\n"
    "FROM meta.clause mc\n"
    "WHERE mc.doc_status IN ('final', 'draft') AND (:agency = '' OR mc.source = :agency)\n"
    "GROUP BY mc.source, mc.doc_id\n"
    "ORDER BY loaded_at DESC, mc.doc_id\n"
    "LIMIT :n OFFSET :o"
)
VERSIONS_SQL = (
    "SELECT mc.doc_id, mc.version_id, max(mc.version_label) AS version_label,\n"
    "  min(mc.valid_from) AS valid_from, max(mc.valid_to) AS valid_to,\n"
    "  max(mc.doc_status) AS doc_status, count(*) AS n_clauses,\n"
    "  max(mc.source_url) AS source_url\n"
    "FROM meta.clause mc\n"
    "WHERE mc.doc_id = ANY(:ids::text[]) AND mc.doc_status IN ('final', 'draft')\n"
    "GROUP BY mc.doc_id, mc.version_id\n"
    "ORDER BY mc.doc_id, valid_from DESC, mc.version_id DESC"
)
KEY_VERSIONS_SQL = (
    "SELECT mc.clause_ver_id, mc.version_id, mc.version_label, mc.valid_from, mc.valid_to,\n"
    "  mc.doc_status\n"
    "FROM meta.clause mc\n"
    "WHERE mc.clause_key = :key AND mc.doc_status = 'final'\n"
    "ORDER BY mc.valid_from DESC, mc.version_id DESC"
)
CHANGE_SQL = (
    "SELECT cc.change_type, cc.change_class, cc.summary, cc.evidence_from, cc.evidence_to,\n"
    "  cc.match_method, cc.match_score, cc.confidence, cc.from_key, cc.run_id\n"
    "FROM meta.clause_change cc\n"
    "WHERE cc.clause_key = :key AND cc.from_ver = :from_ver AND cc.to_ver = :to_ver"
)


def check_key(key: str | None) -> str:
    """`?key=` rules (the `?ver=` rules of D-095 for a clause_key)."""
    if not key:
        raise InvalidError("key is required", hint="key")
    if len(key) > KEY_MAX_CHARS:
        raise InvalidError("key is too long", hint="key")
    try:
        ids.check("clause_key", key)
    except InvalidError as e:
        raise InvalidError("key is not a clause_key", hint="key") from e
    return key


def check_version(value: str | None, field: str) -> str:
    if not value or not ids.is_valid("version_id", value):
        raise InvalidError(field + " is not a version_id", hint=field)
    return value


def check_as_of(as_of: str | None) -> str | None:
    """`YYYY-MM-DD` and a real date (future dates are fine), or None for today."""
    if not as_of:
        return None
    try:
        ids.ymd_int(as_of)
    except InvalidError as e:
        raise InvalidError("as_of is not a date", hint="as_of") from e
    return as_of


def check_agency(agency: str | None) -> str:
    if agency and not ids.SOURCE_RE.match(agency):
        raise InvalidError("unknown agency", hint="agency")
    return agency or ""


def _version(row: dict[str, Any]) -> dict[str, Any]:
    out = {
        "version_id": str(row["version_id"]),
        "version_label": row.get("version_label"),
        "valid_from": date_text(row.get("valid_from")),
        "valid_to": date_text(row.get("valid_to")),
        "doc_status": row.get("doc_status"),
    }
    for extra in ("clause_ver_id", "source_url"):
        if extra in row:
            out[extra] = row.get(extra)
    if "n_clauses" in row:
        out["n_clauses"] = int(row["n_clauses"])
    return out


def documents(sql: Any, agency: str | None, page: Page) -> dict[str, Any]:
    source = check_agency(agency)
    docs = sql.query(DOCS_SQL, {"agency": source, "n": page.fetch, "o": page.offset})
    shown = docs[: page.limit]
    versions: dict[str, list[dict[str, Any]]] = {}
    if shown:
        doc_ids = [str(d["doc_id"]) for d in shown]
        for row in sql.query(VERSIONS_SQL, {"ids": doc_ids}):
            versions.setdefault(str(row["doc_id"]), []).append(_version(row))
    items = [
        {
            "source": str(d["source"]),
            "doc_id": str(d["doc_id"]),
            "versions": versions.get(str(d["doc_id"]), []),
        }
        for d in shown
    ]
    out = page.result(docs)  # the extra row read says whether a next page exists
    out["items"] = items
    return out


def clause_at(sql: Any, key: str | None, as_of: str | None) -> dict[str, Any]:
    clause_key = check_key(key)
    day = check_as_of(as_of)
    result = get_clause(ToolDeps(sql=sql), {"clause_key": clause_key, "as_of": day})
    result["versions"] = [_version(r) for r in sql.query(KEY_VERSIONS_SQL, {"key": clause_key})]
    return result


def _clause_or_none(sql: Any, key: str, version_id: str) -> dict[str, Any] | None:
    try:
        clause: dict[str, Any] = read_clause(
            ToolDeps(sql=sql), {"clause_ver_id": key + "@" + version_id}
        )["clause"]
    except NotFoundError:
        return None
    return clause


def word_diff(old: str, new: str) -> list[dict[str, str]]:
    a, b = TOKEN_RE.findall(old), TOKEN_RE.findall(new)
    out: list[dict[str, str]] = []

    def put(op: str, tokens: list[str]) -> None:
        text = "".join(tokens)
        if not text:
            return
        if out and out[-1]["op"] == op:
            out[-1]["text"] += text
        else:
            out.append({"op": op, "text": text})

    matcher = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            put(OP_EQ, a[i1:i2])
            continue
        put(OP_DEL, a[i1:i2])
        put(OP_ADD, b[j1:j2])
    return out


def clause_diff(
    sql: Any, key: str | None, from_ver: str | None, to_ver: str | None
) -> dict[str, Any]:
    clause_key = check_key(key)
    old_ver, new_ver = check_version(from_ver, "from"), check_version(to_ver, "to")
    rows = sql.query(CHANGE_SQL, {"key": clause_key, "from_ver": old_ver, "to_ver": new_ver})
    change = dict(rows[0]) if rows else None
    old_key = str(change.get("from_key") or clause_key) if change else clause_key
    old = _clause_or_none(sql, old_key, old_ver)
    new = _clause_or_none(sql, clause_key, new_ver)
    if old is None and new is None:
        raise NotFoundError("neither version of the clause exists", hint="key")
    return {
        "clause_key": clause_key,
        "from_key": old_key,
        "from": old,
        "to": new,
        "diff": word_diff(old["text"] if old else "", new["text"] if new else ""),
        "change": change,
    }

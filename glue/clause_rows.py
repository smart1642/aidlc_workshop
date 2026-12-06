"""`meta.clause` rows and their SQL (07-parse-ingest-kb.md 9 step 4~5, 04-data-model.md 4.2, PI-06).

Every column of meta.clause is filled (received decision 검색-R6). `valid_from` / `valid_to` are
the clause window integers shared with kg and the sidecars; display dates are `date`.
Upsert by `clause_ver_id`; an unchanged row is not rewritten (`IS DISTINCT FROM`). Rows of the
document that are missing from the new list become `doc_status = 'invalid'` (D-044, closing in
glue/load.py after the guard).

2nd phase columns: `rules_reviewed` from `clauses[].rules_reviewed` of clauses.json (Q06 · Q07,
07 15; NULL when the parse did not say), `codes` = `rqa_common.codes.clause_codes(number)` (Q11,
D-130; NULL for a clause without a number, the search tool then matches `number`).
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from typing import Any, Optional

from glue.model import Plan, VersionDoc
from rqa_common import codes, lifecycle

_PLACEHOLDER_RE = re.compile(r"\[표 (\d+)\]")

# Columns written by the load, in meta.clause order (updated_at is set by the statement).
COLUMNS = (
    "clause_ver_id",
    "clause_key",
    "doc_id",
    "version_id",
    "text",
    "text_html",
    "text_sha",
    "valid_from",
    "valid_to",
    "doc_status",
    "effective_override",
    "file_sha",
    "parsed_prefix",
    "source",
    "version_label",
    "version_basis",
    "published_at",
    "window_state",
    "section_path",
    "number",
    "lang",
    "source_url",
    "trust",
    "rules_reviewed",
    "codes",
    "run_id",
)
# Literal SQL (no string building): the upsert skips rows whose columns are all unchanged.
UPSERT_SQL = """
INSERT INTO meta.clause (clause_ver_id, clause_key, doc_id, version_id, text, text_html,
  text_sha, valid_from, valid_to, doc_status, effective_override, file_sha, parsed_prefix,
  source, version_label, version_basis, published_at, window_state, section_path, number, lang,
  source_url, trust, rules_reviewed, codes, run_id, updated_at)
VALUES (:clause_ver_id, :clause_key, :doc_id, :version_id, :text, :text_html,
  :text_sha, :valid_from, :valid_to, :doc_status, :effective_override::date, :file_sha,
  :parsed_prefix, :source, :version_label, :version_basis, :published_at::date, :window_state,
  :section_path::text[], :number, :lang, :source_url, :trust, :rules_reviewed::boolean,
  :codes::text[], :run_id, now())
ON CONFLICT (clause_ver_id) DO UPDATE SET
  clause_key = EXCLUDED.clause_key, doc_id = EXCLUDED.doc_id, version_id = EXCLUDED.version_id,
  text = EXCLUDED.text, text_html = EXCLUDED.text_html, text_sha = EXCLUDED.text_sha,
  valid_from = EXCLUDED.valid_from, valid_to = EXCLUDED.valid_to,
  doc_status = EXCLUDED.doc_status, effective_override = EXCLUDED.effective_override,
  file_sha = EXCLUDED.file_sha, parsed_prefix = EXCLUDED.parsed_prefix,
  source = EXCLUDED.source, version_label = EXCLUDED.version_label,
  version_basis = EXCLUDED.version_basis, published_at = EXCLUDED.published_at,
  window_state = EXCLUDED.window_state, section_path = EXCLUDED.section_path,
  number = EXCLUDED.number, lang = EXCLUDED.lang, source_url = EXCLUDED.source_url,
  trust = EXCLUDED.trust, rules_reviewed = EXCLUDED.rules_reviewed, codes = EXCLUDED.codes,
  run_id = EXCLUDED.run_id, updated_at = now()
WHERE (meta.clause.clause_key, meta.clause.doc_id, meta.clause.version_id, meta.clause.text,
  meta.clause.text_html, meta.clause.text_sha, meta.clause.valid_from, meta.clause.valid_to,
  meta.clause.doc_status, meta.clause.effective_override, meta.clause.file_sha,
  meta.clause.parsed_prefix, meta.clause.source, meta.clause.version_label,
  meta.clause.version_basis, meta.clause.published_at, meta.clause.window_state,
  meta.clause.section_path, meta.clause.number, meta.clause.lang, meta.clause.source_url,
  meta.clause.trust, meta.clause.rules_reviewed, meta.clause.codes)
  IS DISTINCT FROM (EXCLUDED.clause_key, EXCLUDED.doc_id, EXCLUDED.version_id, EXCLUDED.text,
  EXCLUDED.text_html, EXCLUDED.text_sha, EXCLUDED.valid_from, EXCLUDED.valid_to,
  EXCLUDED.doc_status, EXCLUDED.effective_override, EXCLUDED.file_sha,
  EXCLUDED.parsed_prefix, EXCLUDED.source, EXCLUDED.version_label, EXCLUDED.version_basis,
  EXCLUDED.published_at, EXCLUDED.window_state, EXCLUDED.section_path, EXCLUDED.number,
  EXCLUDED.lang, EXCLUDED.source_url, EXCLUDED.trust, EXCLUDED.rules_reviewed, EXCLUDED.codes)
"""
# Fingerprint of the stored row (same recipe as row_fingerprint): only changed rows are sent.
FINGERPRINT_SQL = """
SELECT clause_ver_id, doc_status, md5(concat_ws(chr(31), clause_key, doc_id, version_id,
  md5(text), coalesce(md5(text_html), ''), text_sha, valid_from::text, valid_to::text,
  doc_status, coalesce(effective_override::text, ''), file_sha, parsed_prefix, source,
  coalesce(version_label, ''), version_basis, coalesce(published_at::text, ''), window_state,
  array_to_string(section_path, chr(30)), coalesce(number, ''), coalesce(lang, ''),
  coalesce(source_url, ''), trust, coalesce(rules_reviewed::text, ''),
  coalesce(array_to_string(codes, chr(30)), ''))) AS fp
FROM meta.clause WHERE doc_id = :doc_id ORDER BY clause_ver_id
"""
CLOSE_SQL = (
    "UPDATE meta.clause SET doc_status = :invalid, run_id = :run_id, updated_at = now()"
    " WHERE doc_id = :doc_id AND doc_status <> :invalid AND clause_ver_id = ANY(:ids::text[])"
)


def text_html(text: str, tables: Optional[list[str]]) -> Optional[str]:
    """The body with each `[표 n]` placeholder replaced by its table HTML (None without tables)."""
    if not tables:
        return None

    def put(m: re.Match[str]) -> str:
        n = int(m.group(1))
        return tables[n - 1] if 1 <= n <= len(tables) else m.group(0)

    return _PLACEHOLDER_RE.sub(put, text)


def clause_row(plan: Plan, v: VersionDoc, c: Mapping[str, Any], run_id: str) -> dict[str, Any]:
    """One meta.clause row (parameter names = column names)."""
    win = plan.clause_window(c)
    vwin = plan.vwin[v.version_id]
    return {
        "clause_ver_id": c["clause_ver_id"],
        "clause_key": c["clause_key"],
        "doc_id": plan.doc.doc_id,
        "version_id": v.version_id,
        "text": c["text"],
        "text_html": text_html(str(c["text"]), c.get("tables")),
        "text_sha": c["text_sha"],
        "valid_from": win.valid_from,
        "valid_to": win.valid_to,
        "doc_status": lifecycle.version_status(v.doc_status),
        "effective_override": c.get("effective_override") or None,
        "file_sha": v.file_sha,
        "parsed_prefix": v.parsed_prefix,
        "source": plan.doc.source,
        "version_label": v.version_label or None,
        "version_basis": v.version_basis,
        "published_at": v.published_at or None,
        "window_state": vwin.window_state,
        "section_path": [str(s) for s in c.get("section_path") or []],
        "number": c.get("number"),
        "lang": c.get("lang") or plan.doc.lang,
        "source_url": v.source_url,
        "trust": v.trust or "web_official",
        "rules_reviewed": _opt_bool(c.get("rules_reviewed")),
        "codes": codes.clause_codes(c.get("number")) or None,
        "run_id": run_id,
    }


def _opt_bool(value: Any) -> Optional[bool]:
    return value if isinstance(value, bool) else None


def _md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8"), usedforsecurity=False).hexdigest()


def _sql_bool(value: Any) -> str:
    """PostgreSQL `boolean::text` (`true` / `false`, '' for NULL)."""
    return "" if value is None else ("true" if value else "false")


def row_fingerprint(row: Mapping[str, Any]) -> str:
    """Python mirror of FINGERPRINT_SQL (change detection only, not a security hash)."""

    def s(key: str) -> str:
        value = row.get(key)
        return "" if value is None else str(value)

    html = row.get("text_html")
    parts = [
        s("clause_key"), s("doc_id"), s("version_id"), _md5(str(row["text"])),
        _md5(str(html)) if html is not None else "", s("text_sha"), s("valid_from"),
        s("valid_to"), s("doc_status"), s("effective_override"), s("file_sha"),
        s("parsed_prefix"), s("source"), s("version_label"), s("version_basis"),
        s("published_at"), s("window_state"), chr(30).join(row.get("section_path") or []),
        s("number"), s("lang"), s("source_url"), s("trust"), _sql_bool(row.get("rules_reviewed")),
        chr(30).join(row.get("codes") or []),
    ]  # fmt: skip
    return _md5(chr(31).join(parts))


def clause_rows(plan: Plan, run_id: str) -> list[dict[str, Any]]:
    """Every meta.clause row of the document (all loadable versions, deleted articles too)."""
    return [clause_row(plan, v, c, run_id) for v, _, c in plan.clauses()]

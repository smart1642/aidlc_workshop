"""Aurora reads of the web API (11-web.md 3, 05-contracts.md 8.2 · 9.1, D-063 · D-095).

`clause_by_ver(sql, ver)`: `GET /api/clauses?ver=` -> the `clause{}` object of `get_clause`
through the tools implementation (`read_clause`: `clause_ver_id` path, `doc_status IN ('final',
'draft')`, no interval condition, no text window). The web account is `rqa/aurora-app` (read).

`FixtureClauseSql`: the local fake mode's `Sql`. It knows the clauses cited by
contracts/examples/sse/*.txt (the fake Runtime's answers), so "원문" works with `uvicorn` alone.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from rqa_common import ids
from rqa_common.config import bundle_path
from rqa_common.errors import InvalidError
from tools.common import ToolDeps
from tools.search.impl import read_clause

VER_MAX_CHARS = 512


def check_ver(ver: str | None) -> str:
    """`?ver=` rules (D-095): not empty, at most 512 characters, a valid `clause_ver_id`."""
    if not ver:
        raise InvalidError("ver is required", hint="ver")
    if len(ver) > VER_MAX_CHARS:
        raise InvalidError("ver is too long", hint="ver")
    try:
        ids.check("clause_ver_id", ver)
    except InvalidError as e:
        raise InvalidError("ver is not a clause_ver_id", hint="ver") from e
    return ver


def clause_by_ver(sql: Any, ver: str) -> dict[str, Any]:
    """The clause object, or NotFoundError (404)."""
    result = read_clause(ToolDeps(sql=sql), {"clause_ver_id": check_ver(ver)})
    clause: dict[str, Any] = result["clause"]
    return clause


def _ymd(text: str | None) -> int | None:
    return ids.ymd_int(text) if text else None


def fixture_rows(root: Path | None = None) -> dict[str, dict[str, Any]]:
    """`meta.clause`-shaped rows from the citations of the SSE fixtures."""
    folder = root or bundle_path("contracts/examples/sse")
    rows: dict[str, dict[str, Any]] = {}
    for path in sorted(folder.glob("*.txt")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.startswith("data: "):
                continue
            event = json.loads(line[len("data: ") :])
            for c in event.get("citations") or []:
                key = str(c["clause_key"])
                rows[str(c["clause_ver_id"])] = {
                    "clause_ver_id": c["clause_ver_id"],
                    "clause_key": key,
                    "doc_id": key.split("/")[1],
                    "version_id": c["version_id"],
                    "source": c.get("agency") or key.split("/")[0],
                    "version_label": c.get("version_label"),
                    "valid_from": _ymd(c.get("valid_from")),
                    "valid_to": _ymd(c.get("valid_to")) or ids.VALID_TO_OPEN,
                    "doc_status": c["doc_status"],
                    "version_basis": c.get("version_basis") or "effective",
                    "window_state": "closed",
                    "text_sha": c["text_sha"],
                    "file_sha": None,
                    "number": (c.get("section_path") or [None])[-1],
                    "source_url": c.get("source_url"),
                    "trust": c.get("trust"),
                    "published_at": c.get("published_at"),
                    "effective_override": c.get("effective_override"),
                    "section_path": json.dumps(c.get("section_path") or [], ensure_ascii=False),
                    "text": c.get("quote") or "",
                    "text_html": None,
                }
    return rows


class FixtureClauseSql:
    """Answers the one `clause_ver_id` query of `read_clause`; nothing else."""

    def __init__(self, rows: Mapping[str, dict[str, Any]] | None = None) -> None:
        self.rows = dict(rows if rows is not None else fixture_rows())

    def query(self, sql: str, params: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
        cvid = (params or {}).get("cvid")
        row = self.rows.get(str(cvid)) if cvid is not None else None
        return [dict(row)] if row else []

    def execute(self, sql: str, params: Mapping[str, Any] | None = None) -> int:
        raise InvalidError("the web API never writes")

    def batch(self, sql: str, param_sets: Sequence[Mapping[str, Any]], chunk: int = 500) -> int:
        raise InvalidError("the web API never writes")

"""Where check_gold and the metrics read source text (agent-docs/design/12-eval.md 2 · 6.1).

`TextSource` gives three things: the versions of a clause (full records like `meta.clause`:
`clause_ver_id`, `doc_id`, `version_id`, `valid_from`, `valid_to`, `doc_status`, `text`,
`text_html`), the text of a document's raw file (for `locator = doc_meta`) and the text of a raw
key (date snippets). Raw text goes through the same extraction as the collect content hash
(`ingest.collect.core.check_file`, received 06 §5-1); plain text files are read as UTF-8.

- `FixtureSource(dir)` (`--source fixture`, sessions / CI / unit tests, no AWS): `clauses.json`
  (a list of clause records or `{"clauses": [...]}`, like `clauses.json` of parsed/ or the fake
  corpus of `agent/fake_corpus.json`), `docs/{doc_id}.txt` and raw files at `raw/...`.
- `AuroraSource(sql, store)` (`--source aurora`, a person with credentials): `meta.clause` rows;
  document text from the raw file of the newest final version's `file_sha`.
- `ParsedSource(store)` (`--source parsed`, a person): `parsed/{source}/{doc_id}/**/clauses.json`.

`contains(quote, record)` is the citation check's normalisation (`agent.sanitize.norm`, D-102):
the normalised quote is a substring of the normalised text (or of the cell text of `text_html`).
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import Any, Protocol

from agent.sanitize import html_text, norm
from rqa_common import ids
from rqa_common.errors import ForbiddenError, InvalidError, NotFoundError
from rqa_common.ports import ObjectStore, Sql

OPEN_END = ids.CURRENT
RAW_SCAN_MIN_CHARS = 50
UNZIP_MAX_BYTES = 209715200


def extract_text(data: bytes) -> str:
    """Raw file bytes -> text with the collect extraction; unknown formats as UTF-8 text."""
    from ingest.collect import core

    check = core.check_file(
        data,
        formats=list(core.FORMATS),
        content_type=None,
        size={},
        unzip_max_bytes=UNZIP_MAX_BYTES,
        scan_min_chars=RAW_SCAN_MIN_CHARS,
    )
    if check.ok and check.text is not None:
        return check.text
    return data.decode("utf-8", errors="replace")


def contains(quote: str, record: Mapping[str, Any]) -> bool:
    q = norm(quote)
    if not q:
        return False
    if q in norm(str(record.get("text") or "")):
        return True
    html = record.get("text_html")
    return bool(html) and q in norm(html_text(str(html)))


def text_contains(quote: str, text: str | None) -> bool:
    return text is not None and contains(quote, {"text": text})


def ymd_int(value: str | None) -> int | None:
    return int(value.replace("-", "")) if value else None


def pick_version(
    versions: Sequence[Mapping[str, Any]], as_of: str | None
) -> Mapping[str, Any] | None:
    """The final version valid at `as_of` (YYYY-MM-DD); without one (or without `as_of`) the
    current version (open end, else the newest start)."""
    finals = [v for v in versions if v.get("doc_status", "final") == "final"] or list(versions)
    day = ymd_int(as_of)
    if day is not None:
        for v in finals:
            if int(v.get("valid_from") or 0) <= day < int(v.get("valid_to") or OPEN_END):
                return v
    current = [v for v in finals if int(v.get("valid_to") or OPEN_END) == OPEN_END]
    pool = current or finals
    return max(pool, key=lambda v: int(v.get("valid_from") or 0)) if pool else None


def is_current(record: Mapping[str, Any]) -> bool:
    return int(record.get("valid_to") or OPEN_END) == OPEN_END


class TextSource(Protocol):
    def versions(self, clause_key: str) -> list[dict[str, Any]]: ...

    def record(self, clause_ver_id: str) -> dict[str, Any] | None: ...

    def doc_text(self, doc_id: str) -> str | None: ...

    def raw_text(self, raw_key: str) -> str | None: ...

    def collected(self, doc_id: str) -> bool: ...


def _clause_list(data: Any, name: str) -> list[dict[str, Any]]:
    items = data.get("clauses") if isinstance(data, Mapping) else data
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise InvalidError(name + ": a list of clause records or {clauses: [...]} expected")
    out = []
    for item in items:
        rec = dict(item)
        if "clause_key" not in rec or "version_id" not in rec:
            raise InvalidError(name + ": every clause record needs clause_key and version_id")
        rec.setdefault("clause_ver_id", rec["clause_key"] + "@" + rec["version_id"])
        rec.setdefault("doc_id", ids.split_clause_key(rec["clause_key"])[1])
        rec.setdefault("doc_status", "final")
        out.append(rec)
    return out


class _Records:
    """Shared lookups over a list of clause records."""

    def __init__(self, records: Sequence[dict[str, Any]]) -> None:
        self._by_key: dict[str, list[dict[str, Any]]] = {}
        self._by_ver: dict[str, dict[str, Any]] = {}
        for rec in records:
            self._by_key.setdefault(rec["clause_key"], []).append(rec)
            self._by_ver[rec["clause_ver_id"]] = rec

    def versions(self, clause_key: str) -> list[dict[str, Any]]:
        return list(self._by_key.get(clause_key, []))

    def record(self, clause_ver_id: str) -> dict[str, Any] | None:
        return self._by_ver.get(clause_ver_id)

    def doc_ids(self) -> set[str]:
        return {str(r["doc_id"]) for r in self._by_ver.values()}


class FixtureSource(_Records):
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        path = self.root / "clauses.json"
        records = _clause_list(json.loads(path.read_text(encoding="utf-8")), str(path))
        super().__init__(records)

    def _file(self, rel: str) -> Path | None:
        full = (self.root / rel).resolve()
        if self.root not in full.parents:
            raise ForbiddenError("fixture path leaves the fixture folder: " + rel)
        return full if full.is_file() else None

    def doc_text(self, doc_id: str) -> str | None:
        ids.check("doc_id", doc_id)
        path = self._file("docs/" + doc_id + ".txt")
        return path.read_text(encoding="utf-8") if path else None

    def raw_text(self, raw_key: str) -> str | None:
        if not raw_key.startswith("raw/"):
            raise InvalidError("raw_key must start with raw/: " + repr(raw_key))
        path = self._file(raw_key)
        return extract_text(path.read_bytes()) if path else None

    def collected(self, doc_id: str) -> bool:
        return doc_id in self.doc_ids() or self.doc_text(doc_id) is not None


def _store_text(store: ObjectStore, key: str) -> str | None:
    try:
        return extract_text(store.get(key))
    except NotFoundError:
        return None


def _raw_file_text(store: ObjectStore, source: str, doc_id: str, file_sha: str) -> str | None:
    prefix = "raw/" + source + "/" + doc_id + "/" + file_sha + "."
    for key in store.list(prefix):
        if not key.endswith(".meta.json"):
            return _store_text(store, key)
    return None


_CLAUSE_COLUMNS = (
    "clause_ver_id, clause_key, doc_id, version_id, text, text_html, valid_from, valid_to, "
    "doc_status, source, file_sha"
)


class AuroraSource:
    """`meta.clause` through the Data API (`rqa/aurora-readonly`) + raw files from S3."""

    def __init__(self, sql: Sql, store: ObjectStore) -> None:
        self.sql, self.store = sql, store

    def versions(self, clause_key: str) -> list[dict[str, Any]]:
        q = "SELECT " + _CLAUSE_COLUMNS + " FROM meta.clause WHERE clause_key = :k"  # noqa: S608
        return self.sql.query(q + " ORDER BY valid_from", {"k": clause_key})

    def record(self, clause_ver_id: str) -> dict[str, Any] | None:
        q = "SELECT " + _CLAUSE_COLUMNS + " FROM meta.clause WHERE clause_ver_id = :v"  # noqa: S608
        rows = self.sql.query(q, {"v": clause_ver_id})
        return rows[0] if rows else None

    def _newest(self, doc_id: str) -> dict[str, Any] | None:
        rows = self.sql.query(
            "SELECT source, file_sha FROM meta.clause WHERE doc_id = :d AND doc_status = 'final' "
            "ORDER BY valid_from DESC LIMIT 1",
            {"d": doc_id},
        )
        return rows[0] if rows else None

    def doc_text(self, doc_id: str) -> str | None:
        row = self._newest(doc_id)
        if not row:
            return None
        return _raw_file_text(self.store, str(row["source"]), doc_id, str(row["file_sha"]))

    def raw_text(self, raw_key: str) -> str | None:
        return _store_text(self.store, raw_key)

    def collected(self, doc_id: str) -> bool:
        return self._newest(doc_id) is not None


class ParsedSource:
    """Clause bodies from `parsed/{source}/{doc_id}/{file_sha}/{parser_version}/clauses.json`."""

    def __init__(self, store: ObjectStore) -> None:
        self.store = store
        self._docs: dict[tuple[str, str], _Records] = {}
        self._files: dict[tuple[str, str], list[str]] = {}

    def _load(self, source: str, doc_id: str) -> _Records:
        key = (source, doc_id)
        if key not in self._docs:
            records: list[dict[str, Any]] = []
            shas: list[str] = []
            for obj in self.store.list("parsed/" + source + "/" + doc_id + "/"):
                if PurePosixPath(obj).name != "clauses.json":
                    continue
                data = json.loads(self.store.get(obj).decode("utf-8"))
                records.extend(_clause_list(data, obj))
                shas.append(str(data.get("file_sha") or obj.split("/")[3]))
            self._docs[key], self._files[key] = _Records(records), shas
        return self._docs[key]

    def versions(self, clause_key: str) -> list[dict[str, Any]]:
        source, doc_id, _ = ids.split_clause_key(clause_key)
        recs = self._load(source, doc_id).versions(clause_key)
        # parsed/ has no windows: order by version_id and treat the newest as current.
        recs.sort(key=lambda r: str(r["version_id"]))
        out = []
        for n, rec in enumerate(recs):
            nxt = recs[n + 1]["version_id"] if n + 1 < len(recs) else None
            out.append(
                {
                    **rec,
                    "valid_from": ymd_int(str(rec["version_id"])[:10]),
                    "valid_to": ymd_int(str(nxt)[:10]) if nxt else OPEN_END,
                }
            )
        return out

    def record(self, clause_ver_id: str) -> dict[str, Any] | None:
        clause_key, _ = ids.split_clause_ver_id(clause_ver_id)
        for rec in self.versions(clause_key):
            if rec["clause_ver_id"] == clause_ver_id:
                return rec
        return None

    def _source_of(self, doc_id: str) -> str | None:
        for obj in self.store.list("parsed/"):
            parts = obj.split("/")
            if len(parts) > 2 and parts[2] == doc_id:
                return parts[1]
        return None

    def doc_text(self, doc_id: str) -> str | None:
        source = self._source_of(doc_id)
        if source is None:
            return None
        self._load(source, doc_id)
        shas = self._files.get((source, doc_id)) or []
        return _raw_file_text(self.store, source, doc_id, shas[-1]) if shas else None

    def raw_text(self, raw_key: str) -> str | None:
        return _store_text(self.store, raw_key)

    def collected(self, doc_id: str) -> bool:
        return self._source_of(doc_id) is not None

"""curated/kb/ pieces and their KB sidecars (07-parse-ingest-kb.md 11, PI-07).

- one clause = one or more pieces; pieces are cut only here (clauses.json keeps the clause whole).
- body limit `curated.piece_max_tokens` by the estimate "Hangul/Han characters + ceil(other / 4)"
  (D-049): sub-units in order, a unit over the limit goes down to sentences, a sentence over the
  limit stays whole. Tables become Markdown (merged cells expanded); a long table is cut by rows
  with the header repeated. Deleted articles are not written (graph / DB only).
- context header `[agency | title | date 시행/발행 | path (i/n)]` + head sentence from piece 2
  on (GR-20, `header_version` h1). No model-written context.
- sidecar `{"metadataAttributes": {...}}` = contracts/kb_metadata.schema.json, checked before it
  is written; window integers are the clause window shared with meta.clause and kg. 2nd phase
  keys (Q11, D-075 · D-130 · D-131): `codes` = `rqa_common.codes.clause_codes(number)` (the same
  values as meta.clause.codes) and `dup_group` = `rqa_common.codes.dup_group(title)`; a key
  without a value is left out.
Writes skip files whose bytes are unchanged; files missing from the new list are deleted.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any, Optional

from glue.model import Plan, VersionDoc
from rqa_common import codes, ids, lifecycle, s3keys
from rqa_common.errors import InvalidError
from rqa_common.ports import ObjectStore

HEADER_VERSION = "h1"
KB_PREFIX = "curated/kb/"
TITLE_MAX_CHARS = 40
PATH_SEP = " \u203a "  # single right-pointing angle quote between segments (07 11.2)
REQUIRED_META = (
    "agency",
    "doc_type",
    "doc_id",
    "version",
    "valid_from",
    "valid_to",
    "doc_status",
    "version_basis",
    "window_state",
    "language",
    "clause_key",
    "clause_ver_id",
    "piece_no",
    "file_sha",
    "trust",
)
_INT_META = ("valid_from", "valid_to", "piece_no", "published_at")
OPTIONAL_META = ("published_at", "codes", "dup_group")  # left out when unknown / empty
_KO_SOURCES = ("LAW", "MFDS")
_WIDE_RE = re.compile(r"[ᄀ-ᇿ㄰-㆏가-힣㐀-䶿一-鿿]")
_PLACEHOLDER_RE = re.compile(r"\[표 (\d+)\]")
_UNIT_RE = re.compile(
    r"^\s*(?:[①-⑳]|\d+(?:\.\d+)*\.(?:\s|$)|\d+\)|\([0-9a-zA-Z가-힣]{1,4}\)|[가-힣]\.|[가-힣]\))"
)
_SENTENCE_RE = re.compile(r"(?<=[.!?。])\s+|(?<=다\.)\s*")


# --- tokens and tables --------------------------------------------------------------------------


def estimate_tokens(text: str) -> int:
    """The piece limit's definition (D-049): wide characters + ceil(other characters / 4)."""
    wide = len(_WIDE_RE.findall(text))
    other = len(text) - wide
    return wide + math.ceil(other / 4)


class _Table(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[tuple[str, int, int]]] = []
        self._cell: Optional[list[str]] = None
        self._span = (1, 1)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            a = dict(attrs)
            self._cell = []
            self._span = (_span(a.get("rowspan")), _span(a.get("colspan")))
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._cell is not None:
            if not self.rows:
                self.rows.append([])
            text = " ".join("".join(self._cell).split()).replace("|", "\\|")
            self.rows[-1].append((text, self._span[0], self._span[1]))
            self._cell = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)


def _span(value: Optional[str]) -> int:
    try:
        return max(1, min(int(value or "1"), 100))
    except ValueError:
        return 1


def table_grid(html: str) -> list[list[str]]:
    """HTML table -> grid with merged cells expanded (the spanned value repeated per cell)."""
    parser = _Table()
    parser.feed(html)
    grid: dict[tuple[int, int], str] = {}
    for r, row in enumerate(parser.rows):
        c = 0
        for text, rowspan, colspan in row:
            while (r, c) in grid:
                c += 1
            for dr in range(rowspan):
                for dc in range(colspan):
                    grid[(r + dr, c + dc)] = text
            c += colspan
    if not grid:
        return []
    n_rows = max(r for r, _ in grid) + 1
    n_cols = max(c for _, c in grid) + 1
    return [[grid.get((r, c), "") for c in range(n_cols)] for r in range(n_rows)]


def table_markdown(html: str) -> list[str]:
    """Markdown lines of a table (first row = header)."""
    grid = table_grid(html)
    if not grid:
        return []
    lines = ["| " + " | ".join(grid[0]) + " |", "|" + "---|" * len(grid[0])]
    lines += ["| " + " | ".join(row) + " |" for row in grid[1:]]
    return lines


def body_text(text: str, tables: Optional[Sequence[str]]) -> str:
    """The clause body with each `[표 n]` placeholder replaced by its Markdown table."""
    if not tables:
        return text

    def put(m: re.Match[str]) -> str:
        n = int(m.group(1))
        if not 1 <= n <= len(tables):
            return m.group(0)
        return "\n" + "\n".join(table_markdown(tables[n - 1])) + "\n"

    return _PLACEHOLDER_RE.sub(put, text)


# --- cutting into pieces ------------------------------------------------------------------------


def units(body: str) -> list[str]:
    """Sub-units in order: a line with a sub-unit marker (①, 1., (a), 가., 1)) starts a unit; a
    Markdown table block is one unit; other lines continue the current unit."""
    out: list[list[str]] = []
    in_table = False
    for line in body.split("\n"):
        is_table = line.startswith("|")
        starts = is_table != in_table or (not is_table and bool(_UNIT_RE.match(line)))
        if not out or starts:
            out.append([line])
        else:
            out[-1].append(line)
        in_table = is_table
    return [u for u in ("\n".join(lines).strip("\n") for lines in out) if u.strip()]


def _split_unit(unit: str, limit: int) -> list[str]:
    """A unit over the limit: table -> row groups with the header repeated; text -> sentences."""
    lines = unit.split("\n")
    if lines[0].startswith("|") and len(lines) > 3:
        head, rows = lines[:2], lines[2:]
        groups: list[list[str]] = []
        for row in rows:
            if groups and estimate_tokens("\n".join(head + groups[-1] + [row])) <= limit:
                groups[-1].append(row)
            else:
                groups.append([row])
        return ["\n".join(head + g) for g in groups]
    sentences = [s for s in _SENTENCE_RE.split(unit) if s and s.strip()]
    return _pack(sentences, limit, " ") if len(sentences) > 1 else [unit]


def _pack(parts: Sequence[str], limit: int, sep: str) -> list[str]:
    out: list[str] = []
    for part in parts:
        if out and estimate_tokens(out[-1] + sep + part) <= limit:
            out[-1] = out[-1] + sep + part
        else:
            out.append(part)
    return out


def cut_pieces(body: str, limit: int) -> list[str]:
    """Pack sub-units up to the limit; never cut in the middle of a sentence or a table row."""
    expanded: list[str] = []
    for unit in units(body) or [body.strip()]:
        expanded.extend([unit] if estimate_tokens(unit) <= limit else _split_unit(unit, limit))
    return _pack(expanded, limit, "\n") or [""]


def head_sentence(body: str, max_chars: int) -> str:
    """Intro before the first sub-unit marker, else the first sentence; cut to max_chars + `…`."""
    found = units(body)
    first = found[0] if found else body
    head = _SENTENCE_RE.split(first)[0] if _UNIT_RE.match(first) else first
    head = " ".join(head.split())
    return head if len(head) <= max_chars else head[: max_chars - 1] + "…"


def context_header(plan: Plan, v: VersionDoc, clause: Mapping[str, Any], i: int, n: int) -> str:
    """`[agency | title | date 시행|발행 | path (i/n)]` (07 11.2)."""
    title = plan.doc.title or plan.doc.doc_id
    if len(title) > TITLE_MAX_CHARS:
        title = title[: TITLE_MAX_CHARS - 1] + "…"
    if v.version_basis == "collection":
        when = "수집일 기준"
    else:
        when = v.version_id[:10] + (" 시행" if v.version_basis == "effective" else " 발행")
    path = PATH_SEP.join(str(s) for s in (clause.get("section_path") or [])[1:])
    tail = " (" + str(i) + "/" + str(n) + ")" if n > 1 else ""
    return "[" + " | ".join([plan.doc.source, title, when, path]) + tail + "]"


# --- files ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class CuratedFile:
    key: str
    data: bytes
    content_type: str
    clause_ver_id: str


def language(plan: Plan, clause: Mapping[str, Any]) -> str:
    lang = clause.get("lang") or plan.doc.lang
    if lang in ("ko", "en"):
        return str(lang)
    return "ko" if plan.doc.source in _KO_SOURCES else "en"


def sidecar(plan: Plan, v: VersionDoc, clause: Mapping[str, Any], piece_no: int) -> dict[str, Any]:
    win = plan.clause_window(clause)
    vwin = plan.vwin[v.version_id]
    attrs: dict[str, Any] = {
        "agency": plan.doc.source,
        "doc_type": plan.doc.doc_type,
        "doc_id": plan.doc.doc_id,
        "version": v.version_id,
        "valid_from": win.valid_from,
        "valid_to": win.valid_to,
        "doc_status": lifecycle.version_status(v.doc_status),
        "version_basis": v.version_basis,
        "window_state": vwin.window_state,
        "language": language(plan, clause),
        "clause_key": clause["clause_key"],
        "clause_ver_id": clause["clause_ver_id"],
        "piece_no": piece_no,
        "file_sha": v.file_sha,
        "trust": v.trust or "web_official",
    }
    published = ids.ymd_int(v.published_at) if v.published_at else None
    if published is not None:  # unknown -> no key (never null or 0)
        attrs["published_at"] = published
    clause_codes = codes.clause_codes(clause.get("number"))
    if clause_codes:
        attrs["codes"] = clause_codes
    group = codes.dup_group(plan.doc.title)
    if group:
        attrs["dup_group"] = group
    meta = {"metadataAttributes": attrs}
    check_sidecar(meta)
    return meta


def check_sidecar(meta: Mapping[str, Any]) -> None:
    """The writer-side check of kb_metadata.schema.json (no jsonschema in Glue)."""
    attrs = meta.get("metadataAttributes")
    if set(meta) != {"metadataAttributes"} or not isinstance(attrs, Mapping):
        raise InvalidError("sidecar must be {metadataAttributes: {...}}")
    missing = [k for k in REQUIRED_META if attrs.get(k) in (None, "")]
    if missing:
        raise InvalidError("sidecar misses " + ", ".join(missing))
    unknown = sorted(set(attrs) - set(REQUIRED_META) - set(OPTIONAL_META))
    if unknown:
        raise InvalidError("sidecar has unknown keys " + ", ".join(unknown))
    for key in _INT_META:
        if key in attrs and (isinstance(attrs[key], bool) or not isinstance(attrs[key], int)):
            raise InvalidError("sidecar " + key + " must be an integer")
    if "codes" in attrs:
        value = attrs["codes"]
        if not isinstance(value, list) or not value:
            raise InvalidError("sidecar codes must be a non-empty list")
        if not all(isinstance(c, str) and c for c in value):
            raise InvalidError("sidecar codes must be non-empty strings")
    if "dup_group" in attrs and (not isinstance(attrs["dup_group"], str) or not attrs["dup_group"]):
        raise InvalidError("sidecar dup_group must be a non-empty string")
    if attrs["doc_status"] not in ("final", "draft"):
        raise InvalidError("sidecar doc_status must be final or draft")


def clause_files(
    plan: Plan, v: VersionDoc, clause: Mapping[str, Any], limit: int, head_max: int
) -> list[CuratedFile]:
    body = body_text(str(clause["text"]), clause.get("tables"))
    pieces = cut_pieces(body, limit)
    n = len(pieces)
    head = head_sentence(body, head_max) if n > 1 else ""
    out = []
    for i, piece in enumerate(pieces, start=1):
        lines = [context_header(plan, v, clause, i, n)]
        if i > 1 and head:
            lines.append("[머리] " + head)
        lines.append(piece)
        key = s3keys.curated_key(plan.doc.doc_id, str(clause["clause_ver_id"]), i, n)
        meta = sidecar(plan, v, clause, i)
        cvid = str(clause["clause_ver_id"])
        out.append(CuratedFile(key, ("\n".join(lines) + "\n").encode("utf-8"), "text/plain", cvid))
        out.append(
            CuratedFile(
                s3keys.curated_meta_key(key),
                (json.dumps(meta, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"),
                "application/json",
                cvid,
            )
        )
    return out


def build_files(plan: Plan, limit: int = 1500, head_max: int = 200) -> list[CuratedFile]:
    """Every curated file of the document (deleted articles left out)."""
    out: list[CuratedFile] = []
    for v, _, c in plan.clauses():
        if c.get("is_deleted"):
            continue
        out.extend(clause_files(plan, v, c, limit, head_max))
    return out


@dataclass
class WriteResult:
    written_txt: int = 0
    written_meta: int = 0
    deleted: int = 0
    unchanged: int = 0

    @property
    def changed(self) -> int:
        return self.written_txt + self.written_meta + self.deleted


def doc_prefix(doc_id: str) -> str:
    return KB_PREFIX + ids.check("doc_id", doc_id) + "/"


def diff_files(
    store: ObjectStore, doc_id: str, files: Sequence[CuratedFile]
) -> tuple[list[CuratedFile], list[str], int]:
    """(files to write, keys to delete, unchanged count) against what is in S3."""
    existing = set(store.list(doc_prefix(doc_id)))
    wanted = {f.key for f in files}
    to_write = []
    unchanged = 0
    for f in files:
        if f.key in existing and store.get(f.key) == f.data:
            unchanged += 1
        else:
            to_write.append(f)
    return to_write, sorted(existing - wanted), unchanged


def write_files(
    store: ObjectStore, doc_id: str, files: Sequence[CuratedFile], *, delete: bool = True
) -> WriteResult:
    """Write changed files; delete the document's files that are not in the list (D-044)."""
    to_write, to_delete, unchanged = diff_files(store, doc_id, files)
    result = WriteResult(unchanged=unchanged)
    for f in to_write:
        store.put(f.key, f.data, content_type=f.content_type)
        if f.key.endswith(s3keys.METADATA_SUFFIX):
            result.written_meta += 1
        else:
            result.written_txt += 1
    if delete:
        for key in to_delete:
            store.delete(key)
            result.deleted += 1
    return result

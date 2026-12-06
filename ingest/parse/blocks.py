"""Common blocks (07-parse-ingest-kb.md 2.1, contracts/blocks.schema.json).

Adapters build `blocks.json` items through `BlockList` so ids and shapes are uniform:
`block_id` = `b` + 4 digits or more, `page` = 1 for formats without pages, tables as HTML that
keeps merged cells (`rowspan` / `colspan`) and nothing else.
"""

from __future__ import annotations

import html
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any

from rqa_common.enums import BlockAdapter, BlockType

_SPACES_RE = re.compile(r"[ \t\f\v\u00a0\u3000]+")


def clean_text(text: str) -> str:
    """Runs of spaces to one, trailing spaces per line removed, blank edges stripped."""
    lines = [_SPACES_RE.sub(" ", line).strip() for line in text.replace("\r", "\n").split("\n")]
    return "\n".join(line for line in lines if line)


class AdapterError(Exception):
    """The adapter could not read the file (the version fails, or a fallback adapter runs)."""

    def __init__(self, adapter: str, reason: str) -> None:
        super().__init__(adapter + ": " + reason)
        self.adapter = adapter
        self.reason = reason


@dataclass
class BlockList:
    adapter: str
    items: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        BlockAdapter(self.adapter)  # ValueError for an adapter outside the contract enum

    def add(
        self,
        type_: str,
        text: str,
        *,
        level: int | None = None,
        number_label: str | None = None,
        page: int | None = 1,
        table: str | None = None,
        ref: str | None = None,
    ) -> dict[str, Any] | None:
        """Append one block; empty text (and no table) is skipped and returns None."""
        BlockType(type_)
        text = clean_text(text)
        if not text and table is None:
            return None
        block: dict[str, Any] = {
            "block_id": "b" + str(len(self.items) + 1).zfill(4),
            "type": type_,
            "text": text,
            "level": level,
            "number_label": number_label,
            "page": page,
            "table": table,
            "src": {"adapter": self.adapter, "ref": ref or ""},
        }
        self.items.append(block)
        return block


@dataclass
class AdapterOutput:
    """What an adapter hands to the pipeline."""

    blocks: list[dict[str, Any]]
    adapter: str
    title: str | None = None
    api_fields: dict[str, Any] | None = None  # api_xml: dates for identify_dates (07 3 step 6)
    pages: int = 1
    scan_pages: list[int] = field(default_factory=list)
    ocr_pages: list[int] = field(default_factory=list)  # scan pages read by Textract (Q06)
    labelled: bool = False  # True: number_label set from the structure (api_xml), no text labels


# --- tables -----------------------------------------------------------------------------------


@dataclass
class Cell:
    text: str
    rowspan: int = 1
    colspan: int = 1
    header: bool = False


def table_html(rows: Sequence[Sequence[Cell]]) -> str:
    """`<table><tr><td rowspan="2">..</td></tr></table>`: only spans are kept as attributes."""
    out = ["<table>"]
    for row in rows:
        out.append("<tr>")
        for cell in row:
            tag = "th" if cell.header else "td"
            attrs = ""
            if cell.rowspan > 1:
                attrs += ' rowspan="' + str(cell.rowspan) + '"'
            if cell.colspan > 1:
                attrs += ' colspan="' + str(cell.colspan) + '"'
            out.append(
                "<" + tag + attrs + ">" + html.escape(clean_text(cell.text)) + "</" + tag + ">"
            )
        out.append("</tr>")
    out.append("</table>")
    return "".join(out)


def table_text(rows: Sequence[Sequence[Cell]]) -> str:
    """Plain text of a table: cells joined by ` | `, rows by new lines."""
    return "\n".join(" | ".join(clean_text(c.text) for c in row) for row in rows)


class _TableReader(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[Cell]] = []
        self._cell: Cell | None = None
        self._buf: list[str] = []
        self._depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self._depth += 1
        if self._depth > 1:
            return
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            a = dict(attrs)
            self._cell = Cell(
                "", _span(a.get("rowspan")), _span(a.get("colspan")), header=tag == "th"
            )
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "table":
            self._depth -= 1
        if self._depth > 1:
            return
        if tag in ("td", "th") and self._cell is not None:
            self._cell.text = "".join(self._buf)
            if not self.rows:
                self.rows.append([])
            self.rows[-1].append(self._cell)
            self._cell = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._buf.append(data)


def _span(value: str | None) -> int:
    try:
        return max(1, int(value or "1"))
    except ValueError:
        return 1


def read_table(html_text: str) -> list[list[Cell]]:
    """Rows of cells of the first table in the HTML (nested tables become cell text)."""
    reader = _TableReader()
    reader.feed(html_text)
    reader.close()
    return [row for row in reader.rows if row]


def table_shape(rows: Sequence[Sequence[Cell]]) -> tuple[bool, bool]:
    """(merged, row_col_mismatch). Rows are laid on a grid with their spans; a mismatch is a row
    whose width differs from the others (07 7 "표 행·열 불일치")."""
    merged = any(c.rowspan > 1 or c.colspan > 1 for row in rows for c in row)
    carry: dict[int, int] = {}  # column -> rows still covered by a rowspan above
    widths: list[int] = []
    for row in rows:
        col = 0
        taken = {c for c, left in carry.items() if left > 0}
        for cell in row:
            while col in taken:
                col += 1
            for k in range(cell.colspan):
                if cell.rowspan > 1:
                    carry[col + k] = cell.rowspan
            col += cell.colspan
        width = max([col, *[c + 1 for c in taken]]) if (taken or col) else 0
        widths.append(width)
        carry = {c: left - 1 for c, left in carry.items() if left - 1 > 0}
    return merged, len(set(widths)) > 1


def strip_tags(html_text: str) -> str:
    """Text of an HTML fragment (cells separated by spaces)."""
    return unicodedata.normalize("NFC", html.unescape(re.sub(r"<[^>]+>", " ", html_text)))

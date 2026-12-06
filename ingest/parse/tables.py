"""Table -> rows (07-parse-ingest-kb.md 14 "표 → 행", Q06 · PI-17).

- Multi-row header: the leading `th` rows (or the first row when no cell is `th`). Spans are laid
  on a grid; an empty header cell takes the value on its left (왼쪽 값 이어받기); a column name is
  the distinct header texts of that column joined by a space.
- Page break: a table that goes on to the next page is one table (`merge_page_tables`); a row
  whose first cell is empty (and not covered by a rowspan) belongs to the row before it.
- Repeated header: rows equal to the header rows (repeated on a new page) are dropped.
- Symbol matrix: a cell holding only a symbol of `table_rows.symbols` (circle, cross) reads
  `열 이름: 뜻`.

A row becomes the lines `열 이름: 값` (empty cells left out); the first column's value is the row
label. Without a header row the cells are joined by ` | `.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from .blocks import Cell, clean_text, read_table


@dataclass
class GridCell:
    text: str
    header: bool
    spanned: bool  # covered by a rowspan / colspan of another cell


@dataclass
class TableRows:
    columns: list[str]
    rows: list[list[str]] = field(default_factory=list)


def grid(rows: Sequence[Sequence[Cell]]) -> list[list[GridCell]]:
    """Cells laid on a full grid: a span repeats its text in every covered position."""
    out: list[list[GridCell]] = []
    carry: dict[tuple[int, int], GridCell] = {}
    for r, row in enumerate(rows):
        line: list[GridCell] = []
        col = 0
        cells = list(row)
        while cells or (r, col) in carry:
            if (r, col) in carry:
                line.append(carry.pop((r, col)))
                col += 1
                continue
            cell = cells.pop(0)
            text = clean_text(cell.text)
            for dr in range(cell.rowspan):
                for dc in range(cell.colspan):
                    if dr == 0 and dc == 0:
                        continue
                    carry[(r + dr, col + dc)] = GridCell(text, cell.header, True)
            line.append(GridCell(text, cell.header, False))
            for dc in range(1, cell.colspan):
                line.append(carry.pop((r, col + dc)))
            col += cell.colspan
        out.append(line)
    width = max((len(line) for line in out), default=0)
    for line in out:
        line.extend(GridCell("", False, True) for _ in range(width - len(line)))
    return out


def _header_count(g: Sequence[Sequence[GridCell]]) -> int:
    n = 0
    for line in g:
        if line and all(c.header for c in line if c.text or not c.spanned):
            n += 1
        else:
            break
    if n == len(g):
        return max(0, n - 1)  # a table of header cells only: keep the last row as data
    return n or (1 if len(g) > 1 else 0)


def column_names(header: Sequence[Sequence[GridCell]]) -> list[str]:
    width = max((len(line) for line in header), default=0)
    filled: list[list[str]] = []
    for line in header:
        texts: list[str] = []
        for c in range(width):
            text = line[c].text if c < len(line) else ""
            texts.append(text or (texts[-1] if texts else ""))
        filled.append(texts)
    names = []
    for c in range(width):
        parts: list[str] = []
        for texts in filled:
            if texts[c] and texts[c] not in parts:
                parts.append(texts[c])
        names.append(" ".join(parts) or "칸" + str(c + 1))
    return names


def normalize(rows: Sequence[Sequence[Cell]]) -> TableRows:
    g = grid(rows)
    n = _header_count(g)
    header = g[:n]
    columns = column_names(header) if n else []
    header_texts = [[c.text for c in line] for line in header]
    out = TableRows(columns)
    for line in g[n:]:
        texts = [c.text for c in line]
        if header_texts and texts in header_texts:
            continue  # repeated header after a page break
        first = line[0] if line else None
        if out.rows and first is not None and not first.text and not first.spanned:
            prev = out.rows[-1]
            for i, text in enumerate(texts):
                if text and i < len(prev):
                    prev[i] = (prev[i] + " " + text).strip()
            continue
        if any(texts):
            out.rows.append(texts)
    return out


def row_lines(columns: Sequence[str], row: Sequence[str], symbols: Mapping[str, str]) -> list[str]:
    if not columns:
        return [" | ".join(t for t in row if t)]
    lines = []
    for name, text in zip(columns, row, strict=False):
        if not text:
            continue
        lines.append(name + ": " + symbols.get(text, text))
    return lines


def merge_page_tables(blocks: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """A table followed (only header / footer lines between) by a table on the next page is one
    table: the rows are put together, and `normalize` drops the second part's header rows when
    they repeat the first part's. Returns new block dicts with `pages` (inputs are not changed)."""
    out: list[dict[str, Any]] = []
    last: int | None = None  # index in `out` of the table that may go on
    for b in blocks:
        if b["type"] == "header_footer":
            out.append(b)
            continue
        is_table = b["type"] == "table" and bool(b.get("table"))
        page = int(b.get("page") or 1)
        if is_table and last is not None and page == int(out[last].get("page") or 1) + 1:
            prev = out[last]
            merged = dict(prev)
            merged["table"] = str(prev["table"]).removesuffix("</table>") + str(
                b["table"]
            ).removeprefix("<table>")
            merged["text"] = str(prev["text"]) + "\n" + str(b["text"])
            merged["page"] = page
            merged["pages"] = [*prev.get("pages", [int(prev.get("page") or 1)]), page]
            out[last] = merged
            continue
        out.append(dict(b, pages=[page]) if is_table else b)
        last = len(out) - 1 if is_table else None
    return out


def table_rows(html_table: str) -> TableRows:
    return normalize(read_table(html_table))

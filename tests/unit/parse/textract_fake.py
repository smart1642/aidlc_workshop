"""Fake Textract responses (GetDocumentAnalysis shape, LAYOUT + TABLES) for tests (Q06).

Nothing here comes from a real Textract call: the blocks are written by hand with the field
names of the API (BlockType, Id, Page, Text, Confidence, Relationships, RowIndex, ColumnIndex,
RowSpan, ColumnSpan, EntityTypes). `page(...)` builds the blocks of one page of scan.pdf.
"""

from __future__ import annotations

import itertools
from typing import Any

_ids = itertools.count(1)


def _id(prefix: str) -> str:
    return prefix + "-" + str(next(_ids))


def _line(text: str, page: int, conf: float) -> list[dict[str, Any]]:
    words = [
        {"BlockType": "WORD", "Id": _id("w"), "Page": page, "Text": w, "Confidence": conf}
        for w in text.split()
    ]
    line = {
        "BlockType": "LINE",
        "Id": _id("l"),
        "Page": page,
        "Text": text,
        "Confidence": conf,
        "Relationships": [{"Type": "CHILD", "Ids": [w["Id"] for w in words]}],
    }
    return [line, *words]


def layout(kind: str, lines: list[str], page: int, conf: float = 95.0) -> list[dict[str, Any]]:
    """One LAYOUT_* block with its LINE / WORD children."""
    out: list[dict[str, Any]] = []
    line_ids = []
    for text in lines:
        blocks = _line(text, page, conf)
        line_ids.append(blocks[0]["Id"])
        out.extend(blocks)
    head = {
        "BlockType": kind,
        "Id": _id("y"),
        "Page": page,
        "Confidence": conf,
        "Relationships": [{"Type": "CHILD", "Ids": line_ids}],
    }
    return [head, *out]


def table(
    rows: list[list[str]],
    page: int,
    *,
    header_rows: int = 1,
    merge: tuple[int, int, int, int] | None = None,
) -> list[dict[str, Any]]:
    """LAYOUT_TABLE + TABLE + CELLs (+ one MERGED_CELL over rows r0..r1, cols c0..c1, 1-based)."""
    out: list[dict[str, Any]] = []
    cells = []
    by_pos: dict[tuple[int, int], str] = {}
    for r, row in enumerate(rows, start=1):
        for c, text in enumerate(row, start=1):
            words = [
                {"BlockType": "WORD", "Id": _id("w"), "Page": page, "Text": w, "Confidence": 90.0}
                for w in text.split()
            ]
            cell = {
                "BlockType": "CELL",
                "Id": _id("c"),
                "Page": page,
                "RowIndex": r,
                "ColumnIndex": c,
                "RowSpan": 1,
                "ColumnSpan": 1,
                "Confidence": 90.0,
                "Relationships": [{"Type": "CHILD", "Ids": [w["Id"] for w in words]}],
            }
            if r <= header_rows:
                cell["EntityTypes"] = ["COLUMN_HEADER"]
            by_pos[(r, c)] = str(cell["Id"])
            cells.append(cell)
            out.extend(words)
    rels: list[dict[str, Any]] = [{"Type": "CHILD", "Ids": [c["Id"] for c in cells]}]
    if merge:
        r0, r1, c0, c1 = merge
        merged = {
            "BlockType": "MERGED_CELL",
            "Id": _id("m"),
            "Page": page,
            "RowIndex": r0,
            "ColumnIndex": c0,
            "RowSpan": r1 - r0 + 1,
            "ColumnSpan": c1 - c0 + 1,
            "Relationships": [
                {
                    "Type": "CHILD",
                    "Ids": [by_pos[(r, c)] for r in range(r0, r1 + 1) for c in range(c0, c1 + 1)],
                }
            ],
        }
        out.append(merged)
        rels.append({"Type": "MERGED_CELL", "Ids": [merged["Id"]]})
    tbl = {
        "BlockType": "TABLE",
        "Id": _id("t"),
        "Page": page,
        "Confidence": 90.0,
        "Relationships": rels,
    }
    lay = {"BlockType": "LAYOUT_TABLE", "Id": _id("y"), "Page": page, "Confidence": 90.0}
    return [lay, tbl, *cells, *out]


def response(blocks: list[dict[str, Any]], pages: int) -> dict[str, Any]:
    return {"DocumentMetadata": {"Pages": pages}, "JobStatus": "SUCCEEDED", "Blocks": blocks}


def scan_page_response(conf: float = 95.0) -> dict[str, Any]:
    """Page 1 of a scan.pdf: a section header, two numbered paragraphs, a table, a page number."""
    blocks = [
        *layout("LAYOUT_SECTION_HEADER", ["3. Storage"], 1, conf),
        *layout(
            "LAYOUT_TEXT", ["3.1 Materials are stored in a dry room", "away from light."], 1, conf
        ),
        *layout("LAYOUT_TEXT", ["3.2 Records of storage are kept for five years."], 1, conf),
        *table([["Room", "Limit"], ["A", "25 C"], ["B", "8 C"]], 1),
        *layout("LAYOUT_PAGE_NUMBER", ["2"], 1, conf),
    ]
    return response(blocks, 1)

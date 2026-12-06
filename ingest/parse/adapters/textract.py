"""Textract (scan pages) -> blocks (07-parse-ingest-kb.md 14, Q06 · PI-10, D-124).

The state machine runs `StartDocumentAnalysis` (LAYOUT + TABLES) on `_ocr/scan.pdf` (only the
scan pages of the version file, `scan_pdf`) with OutputConfig under `_ocr/out/`, waits, and calls
the parse Lambda again with the job id. The Lambda joins the output pages (`merge_output`) into
`parsed/{source}/{doc_id}/{file_sha}/_ocr/textract.json` once per file; later parses read that
file and Textract is not called again.

`textract.json` (not a contract file; written and read by this module only):

    {"format": "rqa-ocr-1", "job_id": "...", "pages": [3, 5], "blocks": [<Textract Block>...]}

`pages[i]` is the page of the version file that is page `i + 1` of `scan.pdf`; every block's
`Page` is already the version file page.

Block conversion (own code instead of amazon-textract-textractor, D-124): LAYOUT_TITLE ->
heading 1, LAYOUT_SECTION_HEADER -> heading 2, LAYOUT_TEXT / LAYOUT_KEY_VALUE -> paragraph,
LAYOUT_LIST -> its items as list_item, LAYOUT_HEADER / LAYOUT_FOOTER / LAYOUT_PAGE_NUMBER ->
header_footer, LAYOUT_TABLE -> the k-th TABLE of the page as table HTML (MERGED_CELL spans,
COLUMN_HEADER cells as `th`), LAYOUT_FIGURE -> nothing. A page without LAYOUT blocks gives one
paragraph per LINE. `ocr_conf` = mean LINE / WORD confidence of the block (0-100, 1 decimal).
"""

from __future__ import annotations

import io
import json
import statistics
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from ..blocks import AdapterError, BlockList, Cell, table_html, table_text

ADAPTER = "textract"
FORMAT = "rqa-ocr-1"
HEADINGS = {"LAYOUT_TITLE": 1, "LAYOUT_SECTION_HEADER": 2}
PARAGRAPHS = {"LAYOUT_TEXT", "LAYOUT_KEY_VALUE"}
EDGES = {"LAYOUT_HEADER", "LAYOUT_FOOTER", "LAYOUT_PAGE_NUMBER"}


def scan_pdf(data: bytes, pages: Sequence[int]) -> bytes:
    """A PDF of only the given pages (1-based) of `data` (pypdfium2, in the parse lock group)."""
    import pypdfium2 as pdfium

    try:
        src = pdfium.PdfDocument(data)
        new = pdfium.PdfDocument.new()
        new.import_pages(src, [p - 1 for p in pages])
        buf = io.BytesIO()
        new.save(buf)
    except Exception as e:
        raise AdapterError(ADAPTER, "cannot cut scan pages: " + type(e).__name__) from None
    return buf.getvalue()


def merge_output(
    parts: Iterable[Mapping[str, Any]], pages: Sequence[int], job_id: str
) -> dict[str, Any]:
    """Textract output files (GetDocumentAnalysis-shaped JSON, in order) -> textract.json.
    `Page` n of scan.pdf becomes `pages[n - 1]`."""
    blocks: list[dict[str, Any]] = []
    status = None
    for part in parts:
        status = part.get("JobStatus", status)
        for b in part.get("Blocks") or []:
            page = int(b.get("Page") or 1)
            if not 1 <= page <= len(pages):
                raise AdapterError(ADAPTER, "output page " + str(page) + " outside scan.pdf")
            blocks.append(dict(b, Page=pages[page - 1]))
    if status not in (None, "SUCCEEDED"):
        raise AdapterError(ADAPTER, "job status " + str(status))
    return {"format": FORMAT, "job_id": job_id, "pages": list(pages), "blocks": blocks}


def read_doc(data: bytes) -> dict[str, Any]:
    try:
        doc = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise AdapterError(ADAPTER, "unreadable textract.json") from e
    if not isinstance(doc, dict) or doc.get("format") != FORMAT:
        raise AdapterError(ADAPTER, "textract.json is not " + FORMAT)
    return doc


class _Doc:
    def __init__(self, doc: Mapping[str, Any]) -> None:
        self.blocks: list[Mapping[str, Any]] = list(doc.get("blocks") or [])
        self.by_id = {str(b.get("Id")): b for b in self.blocks}

    def children(self, block: Mapping[str, Any], kind: str = "CHILD") -> list[Mapping[str, Any]]:
        out = []
        for rel in block.get("Relationships") or []:
            if rel.get("Type") == kind:
                out.extend(self.by_id[i] for i in rel.get("Ids") or [] if i in self.by_id)
        return out

    def words(self, block: Mapping[str, Any]) -> list[Mapping[str, Any]]:
        return [c for c in self.children(block) if c.get("BlockType") in ("WORD", "LINE")]

    def text(self, block: Mapping[str, Any]) -> str:
        if block.get("BlockType") in ("LINE", "WORD"):
            return str(block.get("Text") or "")
        kids = self.children(block)
        sep = " " if all(k.get("BlockType") == "WORD" for k in kids) else "\n"
        return sep.join(self.text(k) for k in kids)

    def conf(self, block: Mapping[str, Any]) -> float | None:
        leaves = [k for k in self.words(block) if k.get("Confidence") is not None]
        values = [float(k["Confidence"]) for k in leaves] or (
            [float(block["Confidence"])] if block.get("Confidence") is not None else []
        )
        return round(statistics.fmean(values), 1) if values else None

    def table(self, table: Mapping[str, Any]) -> list[list[Cell]]:
        cells = [c for c in self.children(table) if c.get("BlockType") == "CELL"]
        merged = self.children(table, "MERGED_CELL")
        covered: dict[str, tuple[int, int, str] | None] = {}
        for m in merged:
            kids = [k for k in self.children(m) if k.get("BlockType") == "CELL"]
            if not kids:
                continue
            top = min(kids, key=lambda c: (int(c["RowIndex"]), int(c["ColumnIndex"])))
            text = " ".join(t for t in (self.text(k) for k in kids) if t)
            for k in kids:
                covered[str(k["Id"])] = None
            covered[str(top["Id"])] = (
                int(m.get("RowSpan") or 1),
                int(m.get("ColumnSpan") or 1),
                text,
            )
        rows: dict[int, list[tuple[int, Cell]]] = {}
        for c in cells:
            key = str(c.get("Id"))
            if key in covered and covered[key] is None:
                continue
            span = covered.get(key)
            header = "COLUMN_HEADER" in (c.get("EntityTypes") or [])
            cell = (
                Cell(span[2], span[0], span[1], header)
                if span
                else Cell(
                    self.text(c), int(c.get("RowSpan") or 1), int(c.get("ColumnSpan") or 1), header
                )
            )
            rows.setdefault(int(c["RowIndex"]), []).append((int(c["ColumnIndex"]), cell))
        return [[cell for _, cell in sorted(rows[r], key=lambda x: x[0])] for r in sorted(rows)]


def page_confidence(doc: Mapping[str, Any]) -> dict[int, float]:
    """Mean LINE confidence per page (pages without lines are left out)."""
    by_page: dict[int, list[float]] = {}
    for b in doc.get("blocks") or []:
        if b.get("BlockType") == "LINE" and b.get("Confidence") is not None:
            by_page.setdefault(int(b.get("Page") or 1), []).append(float(b["Confidence"]))
    return {p: round(statistics.fmean(v), 1) for p, v in sorted(by_page.items())}


def _add(
    bl: BlockList, type_: str, text: str, page: int, ref: str, conf: float | None, **kw: Any
) -> None:
    block = bl.add(type_, text, page=page, ref=ref, **kw)
    if block is not None:
        block["ocr_conf"] = conf


def blocks_from_textract(
    doc: Mapping[str, Any], pages: Iterable[int] | None = None
) -> list[dict[str, Any]]:
    """Blocks of the given pages (default: every page of textract.json), page order."""
    d = _Doc(doc)
    want = sorted(set(pages if pages is not None else doc.get("pages") or []))
    bl = BlockList(ADAPTER)
    for page in want:
        here = [b for b in d.blocks if int(b.get("Page") or 1) == page]
        layout = [b for b in here if str(b.get("BlockType", "")).startswith("LAYOUT_")]
        tables = [b for b in here if b.get("BlockType") == "TABLE"]
        nested = {
            str(k.get("Id"))
            for b in layout
            if b.get("BlockType") == "LAYOUT_LIST"
            for k in d.children(b)
        }
        if not layout:
            for line in (b for b in here if b.get("BlockType") == "LINE"):
                _add(
                    bl,
                    "paragraph",
                    d.text(line),
                    page,
                    "textract:" + str(line.get("Id")),
                    d.conf(line),
                )
            continue
        for b in layout:
            kind, ref = str(b.get("BlockType")), "textract:" + str(b.get("Id"))
            if str(b.get("Id")) in nested:
                continue
            if kind in HEADINGS:
                _add(bl, "heading", d.text(b), page, ref, d.conf(b), level=HEADINGS[kind])
            elif kind in PARAGRAPHS:
                _add(bl, "paragraph", d.text(b), page, ref, d.conf(b))
            elif kind in EDGES:
                _add(bl, "header_footer", d.text(b), page, ref, d.conf(b))
            elif kind == "LAYOUT_LIST":
                for item in d.children(b):
                    _add(
                        bl,
                        "list_item",
                        d.text(item),
                        page,
                        "textract:" + str(item.get("Id")),
                        d.conf(item),
                    )
            elif kind == "LAYOUT_TABLE":
                if tables:
                    t = tables.pop(0)
                    rows = d.table(t)
                    if rows:
                        _add(
                            bl,
                            "table",
                            table_text(rows),
                            page,
                            "textract:" + str(t.get("Id")),
                            d.conf(t),
                            table=table_html(rows),
                        )
                        continue
                _add(bl, "paragraph", d.text(b), page, ref, d.conf(b))
    return bl.items

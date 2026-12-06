"""pdfplumber PDF -> blocks (07-parse-ingest-kb.md 2 ③): the helper for PDFs.

Used for the per-page character count (scan pages: fewer than `scan.min_chars_per_page`
characters, phase 1 sends them to review and leaves them out) and as the fallback when kordoc
fails. Lines are grouped into paragraphs: a line that starts with a number / scope marker, or a
line after a blank gap, opens a new block; a line set in a clearly larger font than the page's
body text is a heading (levels by font size, largest = 1).
"""

from __future__ import annotations

import io
import re
import statistics
from typing import Any

from ..blocks import AdapterError, AdapterOutput, BlockList

ADAPTER = "pdfplumber"
HEADING_RATIO = 1.15  # line font size / body median at or above this = heading
# A line that starts a new block: numbers, Korean number symbols, (a), article / scope markers.
_START_RE = re.compile(
    r"^(\d{1,3}(\.\d{1,3})*\.?\s|[가-하][.)]\s|\(?[a-z0-9ivx]{1,4}\)\s|제\s*\d+\s*조|§|"
    r"(Chapter|CHAPTER|Annex|ANNEX|Appendix|APPENDIX|Part|PART|Subpart)\s|부\s*칙|\[?별표|\[?별지)"
)
_END_RE = re.compile(r"[.:;。]$")


def _lines(page: Any) -> list[tuple[str, float, float, float]]:
    """(text, size, top, bottom) per text line."""
    out = []
    for line in page.extract_text_lines(return_chars=True, strip=True):
        text = str(line.get("text") or "").strip()
        if not text:
            continue
        sizes = [float(c.get("size") or 0) for c in line.get("chars") or []]
        size = statistics.median(sizes) if sizes else 0.0
        out.append((text, size, float(line.get("top") or 0), float(line.get("bottom") or 0)))
    return out


def _page_blocks(
    bl: BlockList,
    number: int,
    lines: list[tuple[str, float, float, float]],
    body: float,
    heading_sizes: list[float],
) -> None:
    ref = "page" + str(number)
    buf: list[str] = []
    prev_bottom: float | None = None
    for text, size, top, bottom in lines:
        if body and size >= body * HEADING_RATIO:
            if buf:
                bl.add("paragraph", " ".join(buf), page=number, ref=ref)
                buf = []
            rounded = round(size, 1)
            level = heading_sizes.index(rounded) + 1 if rounded in heading_sizes else 1
            bl.add("heading", text, level=level, page=number, ref=ref)
        else:
            gap = prev_bottom is not None and top - prev_bottom > max(size, 1.0) * 0.9
            sentence_end = bool(buf) and bool(_END_RE.search(buf[-1])) and text[:1].isupper()
            if buf and (_START_RE.match(text) or gap or sentence_end):
                bl.add("paragraph", " ".join(buf), page=number, ref=ref)
                buf = []
            buf.append(text)
        prev_bottom = bottom
    if buf:
        bl.add("paragraph", " ".join(buf), page=number, ref=ref)


def parse_pdfplumber(data: bytes, *, scan_min_chars: int = 50) -> AdapterOutput:
    """Blocks of a text PDF. Scan pages (too few characters) are listed and skipped."""
    import pdfplumber
    from pdfminer.pdfparser import PDFSyntaxError

    try:
        pdf = pdfplumber.open(io.BytesIO(data))
    except (PDFSyntaxError, ValueError, TypeError) as e:
        raise AdapterError(ADAPTER, "unreadable PDF: " + type(e).__name__) from None
    except Exception as e:
        raise AdapterError(ADAPTER, "unreadable PDF: " + type(e).__name__) from None
    with pdf:
        pages = [(_lines(p), len((p.extract_text() or "").strip())) for p in pdf.pages]
    if not pages:
        raise AdapterError(ADAPTER, "no pages")
    scan = [i + 1 for i, (_, chars) in enumerate(pages) if chars < scan_min_chars]
    sizes = [s for lines, _ in pages for _, s, _, _ in lines if s > 0]
    body = statistics.median(sizes) if sizes else 0.0
    heading_sizes = sorted(
        {round(s, 1) for s in sizes if body and s >= body * HEADING_RATIO}, reverse=True
    )
    bl = BlockList(ADAPTER)
    for number, (lines, _) in enumerate(pages, start=1):
        if number not in scan:
            _page_blocks(bl, number, lines, body, heading_sizes)
    if not bl.items and not scan:
        raise AdapterError(ADAPTER, "no text")
    return AdapterOutput(blocks=bl.items, adapter=ADAPTER, pages=len(pages), scan_pages=scan)


def page_char_counts(data: bytes) -> list[int]:
    """Characters per page (scan page check for any PDF, whatever adapter made the blocks)."""
    import pdfplumber

    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            return [len((p.extract_text() or "").strip()) for p in pdf.pages]
    except Exception as e:
        raise AdapterError(ADAPTER, "unreadable PDF: " + type(e).__name__) from None

"""Format -> adapter (07-parse-ingest-kb.md 2). One adapter per version file.

| real format (first bytes) | adapter |
| --- | --- |
| XML (national law API body) | `api_xml` |
| HWPX · HWP5 | `kordoc` |
| PDF | `kordoc`, `pdfplumber` when kordoc fails (and always for the per-page character count) |
| HTML | `html` |

Scan pages of a PDF (fewer than `scan.min_chars_per_page` characters) are dropped from the text
adapter's blocks. With the OCR result of the file (`_ocr/textract.json`, Q06) their Textract
blocks take their place, in page order (`ocr_pages`); without it they are only listed.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ingest.collect.core import decode_html, sniff_format

from ..blocks import AdapterError, AdapterOutput
from .api_xml import parse_api_xml
from .html import parse_html
from .kordoc import KordocEngine, parse_kordoc
from .pdfplumber import page_char_counts, parse_pdfplumber
from .textract import blocks_from_textract

__all__ = [
    "AdapterError",
    "AdapterOutput",
    "detect_format",
    "run_adapter",
    "scan_pages",
    "with_ocr",
]


def detect_format(data: bytes) -> str:
    """`xml` · `hwpx` · `hwp` · `pdf` · `html` from the first bytes; AdapterError otherwise."""
    fmt = sniff_format(data)
    if fmt is None:
        raise AdapterError("detect", "unknown file format")
    return fmt


def scan_pages(data: bytes, scan_min_chars: int = 50) -> list[int]:
    """Pages (1-based) of a PDF with fewer characters than `scan_min_chars`."""
    return [i + 1 for i, n in enumerate(page_char_counts(data)) if n < scan_min_chars]


def with_ocr(out: AdapterOutput, ocr_doc: Mapping[str, Any] | None) -> AdapterOutput:
    """Put the Textract blocks of the scan pages among the text blocks (page order, ids again)."""
    if not ocr_doc or not out.scan_pages:
        return out
    done = sorted(set(out.scan_pages) & {int(p) for p in ocr_doc.get("pages") or []})
    if not done:
        return out
    ocr = blocks_from_textract(ocr_doc, done)
    merged = sorted([*out.blocks, *ocr], key=lambda b: int(b.get("page") or 1))  # stable
    for i, b in enumerate(merged, start=1):
        b["block_id"] = "b" + str(i).zfill(4)
    out.blocks = merged
    out.ocr_pages = done
    return out


def run_adapter(
    data: bytes,
    *,
    fmt: str | None = None,
    kordoc_engine: KordocEngine | None = None,
    scan_min_chars: int = 50,
    content_type: str | None = None,
    ocr_doc: Mapping[str, Any] | None = None,
) -> AdapterOutput:
    """Blocks of one version file. Scan pages of a PDF are dropped and listed in `scan_pages`;
    with `ocr_doc` their Textract blocks are added (`ocr_pages`)."""
    fmt = fmt or detect_format(data)
    if fmt == "xml":
        return parse_api_xml(data)
    if fmt == "html":
        return parse_html(decode_html(data, content_type))
    if fmt in ("hwpx", "hwp"):
        return parse_kordoc(data, kordoc_engine)
    if fmt == "pdf":
        chars = page_char_counts(data)
        scan = [i + 1 for i, n in enumerate(chars) if n < scan_min_chars]
        try:
            out = parse_kordoc(data, kordoc_engine)
        except AdapterError:
            return with_ocr(parse_pdfplumber(data, scan_min_chars=scan_min_chars), ocr_doc)
        out.blocks = [b for b in out.blocks if b.get("page") not in scan]
        out.scan_pages = scan
        out.pages = max(out.pages, len(chars))
        out = with_ocr(out, ocr_doc)
        if not out.blocks:
            raise AdapterError("kordoc", "no text outside scan pages")
        return out
    raise AdapterError("detect", "no adapter for format " + repr(fmt))

"""Format -> adapter (07-parse-ingest-kb.md 2). One adapter per version file.

| real format (first bytes) | adapter |
| --- | --- |
| XML (national law API body) | `api_xml` |
| HWPX · HWP5 | `kordoc` |
| PDF | `kordoc`, `pdfplumber` when kordoc fails (and always for the per-page character count) |
| HTML | `html` |
"""

from __future__ import annotations

from ingest.collect.core import decode_html, sniff_format

from ..blocks import AdapterError, AdapterOutput
from .api_xml import parse_api_xml
from .html import parse_html
from .kordoc import KordocEngine, parse_kordoc
from .pdfplumber import page_char_counts, parse_pdfplumber

__all__ = ["AdapterError", "AdapterOutput", "detect_format", "run_adapter"]


def detect_format(data: bytes) -> str:
    """`xml` · `hwpx` · `hwp` · `pdf` · `html` from the first bytes; AdapterError otherwise."""
    fmt = sniff_format(data)
    if fmt is None:
        raise AdapterError("detect", "unknown file format")
    return fmt


def run_adapter(
    data: bytes,
    *,
    fmt: str | None = None,
    kordoc_engine: KordocEngine | None = None,
    scan_min_chars: int = 50,
    content_type: str | None = None,
) -> AdapterOutput:
    """Blocks of one version file. Scan pages of a PDF are dropped and listed in `scan_pages`."""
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
            return parse_pdfplumber(data, scan_min_chars=scan_min_chars)
        out.blocks = [b for b in out.blocks if b.get("page") not in scan]
        out.scan_pages = scan
        out.pages = max(out.pages, len(chars))
        if not out.blocks:
            raise AdapterError("kordoc", "no text outside scan pages")
        return out
    raise AdapterError("detect", "no adapter for format " + repr(fmt))

"""kordoc (HWP · HWPX · PDF) -> blocks (07-parse-ingest-kb.md 2 ②③④, D-041).

The engine is the Node package `kordoc` pinned in ingest/parse/package.json (container image,
Node 24.22.2); it is called through the `kordoc` Python SDK, which keeps one parse worker alive
for the warm Lambda. Unit tests never start the engine: they feed `blocks_from_kordoc` with
engine result JSON written by hand (the shape of kordoc's `ParseSuccess`: `blocks[]` of
`{type, text, level, pageNumber, table: {rows, cols, cells[][]: {text, rowSpan, colSpan}},
children}`).
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from ..blocks import AdapterError, AdapterOutput, BlockList, Cell, table_html, table_text

ADAPTER = "kordoc"
PACKAGE_JSON = Path(__file__).resolve().parents[1] / "package.json"
# Engine options: raw blocks only, no OCR (scan pages are phase 2, Q06), no images.
PARSE_OPTIONS: dict[str, Any] = {"ocr": False, "images": False}

KordocEngine = Callable[[bytes], Mapping[str, Any]]


def engine_version(package_json: Path = PACKAGE_JSON) -> str:
    """The exact kordoc version pinned in ingest/parse/package.json (`+kordoc-{v}`, D-039)."""
    try:
        data = json.loads(package_json.read_text(encoding="utf-8"))
        version = str(data["dependencies"]["kordoc"])
    except (OSError, KeyError, ValueError) as e:
        raise AdapterError(ADAPTER, "kordoc is not pinned in " + package_json.name) from e
    if not version or not version[0].isdigit() or any(c in version for c in "^~<>=* "):
        raise AdapterError(ADAPTER, "kordoc must be an exact version, got " + repr(version))
    return version


_CLIENT: Any = None


def sdk_engine(data: bytes) -> Mapping[str, Any]:
    """Parse with the kordoc SDK (worker reused across calls of a warm Lambda).

    The engine path comes from KORDOC_NODE / KORDOC_CLI (set in the Dockerfile).
    """
    global _CLIENT
    try:
        from kordoc import KordocClient, KordocError
    except ImportError as e:  # pragma: no cover - the parse group installs it
        raise AdapterError(ADAPTER, "kordoc SDK is not installed") from e
    try:
        if _CLIENT is None:
            timeout = float(os.environ.get("RQA_KORDOC_TIMEOUT_S", "600"))
            _CLIENT = KordocClient(request_timeout=timeout).start()  # spawns the Node worker
        result = _CLIENT.parse_bytes(data, **PARSE_OPTIONS)
    except KordocError as e:
        client, _CLIENT = _CLIENT, None  # a crashed or timed-out worker is replaced next call
        if client is not None:
            client.close()
        raise AdapterError(ADAPTER, "engine error " + type(e).__name__) from None
    raw: Mapping[str, Any] = result.raw
    return raw


def _cells(table: Mapping[str, Any]) -> list[list[Cell]]:
    rows: list[list[Cell]] = []
    for row in table.get("cells") or []:
        rows.append(
            [
                Cell(
                    str(c.get("text") or ""),
                    int(c.get("rowSpan") or 1),
                    int(c.get("colSpan") or 1),
                    bool(c.get("isHeader")),
                )
                for c in row
                if isinstance(c, Mapping)
            ]
        )
    return [r for r in rows if r]


def _walk(bl: BlockList, blocks: Sequence[Any], ref: str, page: int) -> None:
    for i, raw in enumerate(blocks):
        if not isinstance(raw, Mapping):
            continue
        here = ref + "[" + str(i) + "]"
        pg = int(raw.get("pageNumber") or page)
        kind = raw.get("type")
        text = str(raw.get("text") or "")
        if kind == "heading":
            bl.add("heading", text, level=int(raw.get("level") or 1), page=pg, ref=here)
        elif kind == "paragraph":
            bl.add("paragraph", text, page=pg, ref=here)
        elif kind == "list":
            if text:
                bl.add("list_item", text, page=pg, ref=here)
            _walk(bl, raw.get("children") or [], here + ".children", pg)
        elif kind == "table" and isinstance(raw.get("table"), Mapping):
            table = raw["table"]
            if table.get("caption"):
                bl.add("caption", str(table["caption"]), page=pg, ref=here + ".caption")
            rows = _cells(table)
            if rows:
                bl.add("table", table_text(rows), page=pg, table=table_html(rows), ref=here)
        # image / separator: no text (figures keep their caption only, 07 4.1)


def blocks_from_kordoc(raw: Mapping[str, Any]) -> AdapterOutput:
    """Engine result JSON -> AdapterOutput. A failed result raises AdapterError(code)."""
    if not raw.get("success"):
        raise AdapterError(ADAPTER, str(raw.get("code") or "PARSE_ERROR"))
    bl = BlockList(ADAPTER)
    _walk(bl, raw.get("blocks") or [], "blocks", 1)
    if not bl.items:
        raise AdapterError(ADAPTER, "no text blocks")
    meta = raw.get("metadata") if isinstance(raw.get("metadata"), Mapping) else {}
    return AdapterOutput(
        blocks=bl.items,
        adapter=ADAPTER,
        title=str(meta.get("title")) if meta and meta.get("title") else None,
        pages=int(raw.get("pageCount") or max(int(b["page"] or 1) for b in bl.items)),
    )


def parse_kordoc(data: bytes, engine: KordocEngine | None = None) -> AdapterOutput:
    """Run the engine (default: the SDK) and convert its result."""
    return blocks_from_kordoc((engine or sdk_engine)(data))

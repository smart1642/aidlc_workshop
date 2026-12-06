"""HTML web documents -> blocks (07-parse-ingest-kb.md 2, received 12 #20).

h1~h4 -> heading (level = n), p · li -> paragraph · list_item, table -> table (HTML that keeps
`rowspan` / `colspan`, plus a plain text), `caption` -> caption. Text outside those elements
(inside div / section ...) becomes a paragraph at the next block boundary. script, style,
noscript, nav, header, footer, form and template are skipped. Pages: one (page = 1).
"""

from __future__ import annotations

from html.parser import HTMLParser

from ..blocks import AdapterError, AdapterOutput, BlockList, Cell, table_html, table_text

ADAPTER = "html"
_SKIP = {"script", "style", "noscript", "nav", "header", "footer", "form", "template", "svg"}
_HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 4, "h6": 4}
_BREAKS = {
    "div",
    "section",
    "article",
    "main",
    "aside",
    "br",
    "hr",
    "ul",
    "ol",
    "dl",
    "dd",
    "dt",
    "blockquote",
    "pre",
    "body",
}


class _Reader(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.bl = BlockList(ADAPTER)
        self.title: str | None = None
        self._skip = 0
        self._buf: list[str] = []
        self._kind: tuple[str, int | None] = ("paragraph", None)
        self._in_title = False
        self._title_buf: list[str] = []
        # table state (nested tables are flattened into the outer cell text)
        self._table_depth = 0
        self._rows: list[list[Cell]] = []
        self._cell: Cell | None = None
        self._cell_buf: list[str] = []
        self._caption: list[str] | None = None
        self._n = 0

    def _flush(self) -> None:
        text = "".join(self._buf)
        kind, level = self._kind
        self._n += 1
        self.bl.add(kind, text, level=level, ref="html[" + str(self._n) + "]")
        self._buf = []
        self._kind = ("paragraph", None)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIP:
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "title":
            self._in_title = True
            return
        if tag == "table":
            self._table_depth += 1
            if self._table_depth == 1:
                self._flush()
                self._rows = []
            return
        if self._table_depth:
            if self._table_depth > 1:
                return
            if tag == "caption":
                self._caption = []
            elif tag == "tr":
                self._rows.append([])
            elif tag in ("td", "th"):
                a = dict(attrs)
                self._cell = Cell("", _span(a.get("rowspan")), _span(a.get("colspan")), tag == "th")
                self._cell_buf = []
            return
        if tag in _HEADINGS:
            self._flush()
            self._kind = ("heading", _HEADINGS[tag])
        elif tag == "li":
            self._flush()
            self._kind = ("list_item", None)
        elif tag == "p" or tag in _BREAKS:
            self._flush()

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP:
            self._skip = max(0, self._skip - 1)
            return
        if self._skip:
            return
        if tag == "title":
            self._in_title = False
            self.title = "".join(self._title_buf).strip() or None
            return
        if self._table_depth:
            if tag == "table":
                self._table_depth -= 1
                if self._table_depth == 0:
                    self._end_table()
                return
            if self._table_depth > 1:
                return
            if tag == "caption" and self._caption is not None:
                self._n += 1
                self.bl.add("caption", "".join(self._caption), ref="html[" + str(self._n) + "]")
                self._caption = None
            elif tag in ("td", "th") and self._cell is not None:
                self._cell.text = "".join(self._cell_buf)
                if not self._rows:
                    self._rows.append([])
                self._rows[-1].append(self._cell)
                self._cell = None
            return
        if tag in _HEADINGS or tag in ("li", "p") or tag in _BREAKS:
            self._flush()

    def _end_table(self) -> None:
        rows = [r for r in self._rows if r]
        if rows:
            self._n += 1
            self.bl.add(
                "table", table_text(rows), table=table_html(rows), ref="html[" + str(self._n) + "]"
            )
        self._rows = []

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._in_title:
            self._title_buf.append(data)
        elif self._table_depth:
            if self._caption is not None:
                self._caption.append(data)
            elif self._cell is not None:
                self._cell_buf.append(data)
        else:
            self._buf.append(data)


def _span(value: str | None) -> int:
    try:
        return max(1, int(value or "1"))
    except ValueError:
        return 1


def parse_html(text: str) -> AdapterOutput:
    """Blocks of an HTML page. AdapterError when it holds no text."""
    reader = _Reader()
    reader.feed(text)
    reader.close()
    reader._flush()
    if not reader.bl.items:
        raise AdapterError(ADAPTER, "no text")
    return AdapterOutput(blocks=reader.bl.items, adapter=ADAPTER, title=reader.title)

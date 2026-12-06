"""Running headers / footers and number labels (07-parse-ingest-kb.md 3 steps 3 · 2.1).

`mark_headers`: a line repeated at the top (first two blocks) or bottom (last two blocks) of at
least `parse.header_min_pages` pages, digits compared as `#`, plus the source's
`parse.header_patterns` / `footer_patterns`, becomes `header_footer` (the splitter skips it).

`assign_labels`: fills `number_label` of text blocks from the method's patterns in
clause_rules.yaml (the structured api_xml blocks already carry theirs).
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from typing import Any

from .rules import MethodRules

_DIGITS_RE = re.compile(r"\d+")
_WS_RE = re.compile(r"\s+")
EDGE = 2  # "the same place ±1 line": the first / last two blocks of a page


def _norm(text: str) -> str:
    return _WS_RE.sub(" ", _DIGITS_RE.sub("#", text)).strip()


def mark_headers(
    blocks: list[dict[str, Any]],
    *,
    min_pages: int,
    header_patterns: Iterable[str] = (),
    footer_patterns: Iterable[str] = (),
) -> int:
    """Set `type = header_footer` in place. Returns how many blocks were marked."""
    patterns = [re.compile(p) for p in [*header_patterns, *footer_patterns]]
    by_page: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for b in blocks:
        if b["type"] != "table":
            by_page[int(b.get("page") or 1)].append(b)
    seen: dict[tuple[str, str], set[int]] = defaultdict(set)
    if len(by_page) >= min_pages:
        for page, items in by_page.items():
            for where, edge in (("top", items[:EDGE]), ("bottom", items[-EDGE:])):
                for b in edge:
                    seen[(where, _norm(b["text"]))].add(page)
    repeated = {key for key, pages in seen.items() if len(pages) >= min_pages}
    marked = 0
    for page_items in by_page.values():
        edges = [("top", b) for b in page_items[:EDGE]] + [
            ("bottom", b) for b in page_items[-EDGE:]
        ]
        hits = {id(b) for where, b in edges if (where, _norm(b["text"])) in repeated}
        for b in page_items:
            if b["type"] == "header_footer":
                continue
            if id(b) in hits or any(p.search(b["text"]) for p in patterns):
                b["type"] = "header_footer"
                marked += 1
    return marked


def _first_label(text: str, patterns: Sequence[re.Pattern[str]]) -> str | None:
    for p in patterns:
        m = p.match(text)
        if m:
            return m.group("label")
    return None


def assign_labels(blocks: list[dict[str, Any]], method: MethodRules) -> None:
    """number_label from scope markers, clause labels, (a) paragraphs and number styles."""
    patterns = [
        *(mk.pattern for mk in method.scope_markers),
        *method.clause_labels,
        *([method.paragraph_label] if method.paragraph_label else []),
        *(s.pattern for s in method.styles),
    ]
    for b in blocks:
        if b.get("number_label") or b["type"] in ("header_footer", "table"):
            continue
        b["number_label"] = _first_label(b["text"], patterns)

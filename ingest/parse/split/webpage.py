"""Method `webpage` (07-parse-ingest-kb.md 14, Q06): a page of fields is one clause `h.1`.

A table whose rows all have two cells is a field list: each row becomes the line `칸 이름: 값`
(the table is not kept as a table). Other tables stay tables (placeholder in the body).
"""

from __future__ import annotations

from typing import Any

from ..blocks import clean_text, read_table
from ..rules import Rules
from .common import Draft, SplitContext, SplitResult, finish

METHOD = "webpage"


def field_lines(html_table: str) -> list[str] | None:
    """`칸 이름: 값` lines when every row has exactly two cells, else None."""
    rows = read_table(html_table)
    if not rows or any(len(r) != 2 for r in rows):
        return None
    lines = []
    for name, value in rows:
        n, v = clean_text(name.text), clean_text(value.text)
        if n or v:
            lines.append(n + ": " + v if n else v)
    return lines


def split_webpage(blocks: list[dict[str, Any]], ctx: SplitContext, rules: Rules) -> SplitResult:
    m = rules.method(METHOD)
    res = SplitResult(METHOD, [], m.key_stability)
    title = ctx.title or next((b["text"] for b in blocks if b["type"] == "heading"), ctx.doc_id)
    draft = Draft((), "h.1", [title])
    for b in blocks:
        if b["type"] == "header_footer":
            continue
        fields = field_lines(str(b["table"])) if b["type"] == "table" and b.get("table") else None
        if fields is None:
            draft.add(b, rules.table_placeholder)
            continue
        draft.lines.extend(fields)
        page = int(b.get("page") or 1)
        if page not in draft.pages:
            draft.pages.append(page)
        draft.block_ids.append(b["block_id"])
    return finish([draft] if draft.lines else [], ctx, rules, m, res)

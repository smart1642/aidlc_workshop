"""Method `table_rows` (07-parse-ingest-kb.md 14 "표 → 행", Q06): one clause per table row.

Keys `[scope/]r.{table}.{row}` (04 7.2 `row`; table and row numbers from 1 within the scope).
Scope markers (별표 · Annex · Appendix) restart the table numbering. Tables that go on to the
next page are joined first (`tables.merge_page_tables`), rows are read by `tables.normalize`
(header carry, continuation rows, repeated headers) and written as `열 이름: 값` lines with the
symbol meanings of `table_rows.symbols`. Text outside tables goes to the scope's `0` clause.
"""

from __future__ import annotations

from typing import Any

from ..rules import Rules
from ..tables import merge_page_tables, row_lines, table_rows
from .common import Draft, SplitContext, SplitResult, finish, is_title_line

METHOD = "table_rows"


def split_table_rows(blocks: list[dict[str, Any]], ctx: SplitContext, rules: Rules) -> SplitResult:
    m = rules.method(METHOD)
    res = SplitResult(METHOD, [], m.key_stability)
    placeholder = rules.table_placeholder
    title = ctx.title or next((b["text"] for b in blocks if b["type"] == "heading"), ctx.doc_id)
    drafts: list[Draft] = []
    scope: tuple[str, ...] = ()
    scope_title: list[str] = []
    intro: Draft | None = None
    n_table = 0
    for b in merge_page_tables(blocks):
        if b["type"] == "header_footer":
            continue
        text = b["text"]
        marker = next((mk for mk in m.scope_markers if mk.pattern.match(text)), None)
        if marker is not None and b["type"] != "table" and is_title_line(b):
            scope = (marker.pattern.match(text).group("label"),)  # type: ignore[union-attr]
            scope_title, intro, n_table = [text], None, 0
            intro = Draft(scope, "0", [title, text], head_line=True)
            drafts.append(intro)
            intro.add(b, placeholder)
            continue
        if b["type"] == "table" and b.get("table"):
            n_table += 1
            parsed = table_rows(str(b["table"]))
            pages = [int(p) for p in b.get("pages") or [b.get("page") or 1]]
            for i, row in enumerate(parsed.rows, start=1):
                d = Draft(scope, "r." + str(n_table) + "." + str(i), [title, *scope_title])
                d.lines = row_lines(parsed.columns, row, m.symbols)
                d.pages = list(pages)
                d.block_ids = [b["block_id"]]
                d.title_words = list(parsed.columns)
                drafts.append(d)
            continue
        if intro is None:
            if b["type"] == "heading" and text == title:
                continue
            intro = Draft(scope, "0", [title, *scope_title])
            drafts.append(intro)
        intro.add(b, placeholder)
    return finish(drafts, ctx, rules, m, res)

"""Method `parts_only` (07-parse-ingest-kb.md 14, Q06): excerpts keep only their parts.

A scope marker title line (Annex · Appendix · Part · 별표 in clause_rules.yaml) opens a clause
whose key is the scope alone (`Annex2`); a level-1 heading that is not a scope marker opens
`h.{k}` (order of appearance); text before both is `0`. Nothing deeper makes a boundary.
"""

from __future__ import annotations

from typing import Any

from ..rules import Rules
from .common import Draft, SplitContext, SplitResult, finish, is_title_line

METHOD = "parts_only"


def split_parts_only(blocks: list[dict[str, Any]], ctx: SplitContext, rules: Rules) -> SplitResult:
    m = rules.method(METHOD)
    res = SplitResult(METHOD, [], m.key_stability)
    placeholder = rules.table_placeholder
    title = ctx.title or next((b["text"] for b in blocks if b["type"] == "heading"), ctx.doc_id)
    levels = [
        int(b["level"])
        for b in blocks
        if b["type"] == "heading" and b.get("level") and b["text"] != title
    ]
    top = min(levels) if levels else 1
    drafts: list[Draft] = []
    cur: Draft | None = None
    h_count = 0
    for b in blocks:
        if b["type"] == "header_footer":
            continue
        text = b["text"]
        marker = next((mk for mk in m.scope_markers if mk.pattern.match(text)), None)
        if marker is not None and is_title_line(b):
            label = marker.pattern.match(text).group("label")  # type: ignore[union-attr]
            cur = Draft((label,), None, [title, text], head_line=True)
            drafts.append(cur)
            cur.add(b, placeholder)
            continue
        if b["type"] == "heading" and int(b.get("level") or top) == top and text != title:
            h_count += 1
            cur = Draft((), "h." + str(h_count), [title, text], head_line=True)
            drafts.append(cur)
            cur.add(b, placeholder)
            continue
        if cur is None:
            if b["type"] == "heading" and text == title:
                continue
            cur = Draft((), "0", [title])
            drafts.append(cur)
        cur.add(b, placeholder)
    return finish(drafts, ctx, rules, m, res)

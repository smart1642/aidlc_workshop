"""Method `whole`: the whole document is one clause `h.1` (07-parse-ingest-kb.md 4.2)."""

from __future__ import annotations

from typing import Any

from ..rules import Rules
from .common import Draft, SplitContext, SplitResult, finish

METHOD = "whole"


def split_whole(blocks: list[dict[str, Any]], ctx: SplitContext, rules: Rules) -> SplitResult:
    m = rules.method(METHOD)
    res = SplitResult(METHOD, [], m.key_stability)
    title = ctx.title or next((b["text"] for b in blocks if b["type"] == "heading"), ctx.doc_id)
    draft = Draft((), "h.1", [title])
    for b in blocks:
        if b["type"] != "header_footer":
            draft.add(b, rules.table_placeholder)
    return finish([draft] if draft.lines else [], ctx, rules, m, res)

"""Blocks -> clauses (07-parse-ingest-kb.md 4 · 5): method choice and dispatch.

Method order (4): the document row's `parse.method` -> the source row's `parse.method` -> the
default from `api.kind` (`law` / `admrul` -> `law_kr`, `ecfr` -> `law_cfr`, else `numbered`).
Phase 1 splits with `law_kr` · `law_cfr` · `numbered` · `whole`; Q06 adds `outline`,
`parts_only`, `table_rows` and `webpage`. `outline` is also chosen automatically when the method
is not set on the document row and the title lines carry more roman / capital markers than
dotted numbers (`pick_method`, 07 14). `baseline` is the fallback path (Q07).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from rqa_common.errors import InvalidError

from ..rules import Rules
from .common import Draft, SplitContext, SplitResult
from .law_cfr import split_law_cfr
from .law_kr import split_law_kr
from .numbered import outline_markers, split_numbered, split_outline
from .parts_only import split_parts_only
from .table_rows import split_table_rows
from .webpage import split_webpage
from .whole import split_whole

__all__ = ["Draft", "SplitContext", "SplitResult", "choose_method", "pick_method", "split"]

SPLITTERS: dict[str, Callable[[list[dict[str, Any]], SplitContext, Rules], SplitResult]] = {
    "law_kr": split_law_kr,
    "law_cfr": split_law_cfr,
    "numbered": split_numbered,
    "whole": split_whole,
    "outline": split_outline,
    "parts_only": split_parts_only,
    "table_rows": split_table_rows,
    "webpage": split_webpage,
}
_API_DEFAULT = {"law": "law_kr", "admrul": "law_kr", "ecfr": "law_cfr"}


def choose_method(source_cfg: Mapping[str, Any], doc_row: Mapping[str, Any] | None) -> str:
    for layer in (doc_row or {}, source_cfg):
        method = (layer.get("parse") or {}).get("method")
        if method:
            return str(method)
    kind = (source_cfg.get("api") or {}).get("kind")
    return _API_DEFAULT.get(str(kind), "numbered") if kind else "numbered"


def pick_method(
    source_cfg: Mapping[str, Any],
    doc_row: Mapping[str, Any] | None,
    blocks: list[dict[str, Any]],
    rules: Rules,
) -> str:
    """`choose_method`, then the outline choice (07 14): a `numbered` method that the document row
    does not set becomes `outline` when roman / capital title markers number at least
    `outline.min_markers` and more than the dotted numbers."""
    method = choose_method(source_cfg, doc_row)
    if method != "numbered" or ((doc_row or {}).get("parse") or {}).get("method"):
        return method
    outline = rules.methods.get("outline")
    if outline is None:
        return method
    marks, dots = outline_markers(blocks, rules)
    return "outline" if marks >= outline.min_markers and marks > dots else method


def split(
    blocks: list[dict[str, Any]], method: str, ctx: SplitContext, rules: Rules
) -> SplitResult:
    try:
        splitter = SPLITTERS[method]
    except KeyError:
        raise InvalidError("no splitter for method " + repr(method)) from None
    return splitter(blocks, ctx, rules)

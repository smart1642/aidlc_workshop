"""Blocks -> clauses (07-parse-ingest-kb.md 4 · 5): method choice and dispatch.

Method order (4): the document row's `parse.method` -> the source row's `parse.method` -> the
default from `api.kind` (`law` / `admrul` -> `law_kr`, `ecfr` -> `law_cfr`, else `numbered`).
Phase 1 splits with `law_kr` · `law_cfr` · `numbered` · `whole`; other enum values (`outline`,
`webpage`, `table_rows`, `baseline`) are phase 2 and fail the version here.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from rqa_common.errors import InvalidError

from ..rules import Rules
from .common import Draft, SplitContext, SplitResult
from .law_cfr import split_law_cfr
from .law_kr import split_law_kr
from .numbered import split_numbered
from .whole import split_whole

__all__ = ["Draft", "SplitContext", "SplitResult", "choose_method", "split"]

SPLITTERS: dict[str, Callable[[list[dict[str, Any]], SplitContext, Rules], SplitResult]] = {
    "law_kr": split_law_kr,
    "law_cfr": split_law_cfr,
    "numbered": split_numbered,
    "whole": split_whole,
}
_API_DEFAULT = {"law": "law_kr", "admrul": "law_kr", "ecfr": "law_cfr"}


def choose_method(source_cfg: Mapping[str, Any], doc_row: Mapping[str, Any] | None) -> str:
    for layer in (doc_row or {}, source_cfg):
        method = (layer.get("parse") or {}).get("method")
        if method:
            return str(method)
    kind = (source_cfg.get("api") or {}).get("kind")
    return _API_DEFAULT.get(str(kind), "numbered") if kind else "numbered"


def split(
    blocks: list[dict[str, Any]], method: str, ctx: SplitContext, rules: Rules
) -> SplitResult:
    try:
        splitter = SPLITTERS[method]
    except KeyError:
        raise InvalidError("method " + repr(method) + " is not split in phase 1") from None
    return splitter(blocks, ctx, rules)

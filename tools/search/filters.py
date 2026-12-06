"""Filters `search_clauses` adds on its own (09-retrieval-agent.md 2.2, D-030).

- agency groups: an agency the LLM chose widens to its whole group in config/agency_groups.yaml;
- doc_type: kept only when the query names that kind (`doc_type_terms` of the same file);
- KB filter: the forced conditions as a neutral list for the `VectorSearch` port. The adapter
  (`rqa_common.adapters.bedrock_kb`) turns `{"all": [{"key", "op", "value"}]}` into the KB syntax.
"""

from __future__ import annotations

import functools
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from rqa_common.config import bundle_path
from rqa_common.errors import ConfigError
from rqa_common.ids import ymd_int
from tools.common import COLLECTION_BASIS, TIME_QUERY_WINDOWS, statuses

GROUPS_FILE = "config/agency_groups.yaml"
DOC_TYPE_TERMS_KEY = "doc_type_terms"


@functools.lru_cache(maxsize=2)
def _load(path: str) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    try:
        import yaml

        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
    except OSError as e:
        raise ConfigError("cannot read " + GROUPS_FILE, hint=path) from e
    if not isinstance(data, Mapping):
        raise ConfigError(GROUPS_FILE + " must be a mapping")
    terms_raw = data.get(DOC_TYPE_TERMS_KEY) or {}
    if not isinstance(terms_raw, Mapping):
        raise ConfigError(GROUPS_FILE + ": doc_type_terms must map a doc_type to words")
    groups: dict[str, list[str]] = {}
    for name, codes in data.items():
        if name == DOC_TYPE_TERMS_KEY:
            continue
        if not isinstance(codes, list) or not codes:
            raise ConfigError(GROUPS_FILE + ": group " + str(name) + " needs a list of sources")
        groups[str(name)] = [str(c) for c in codes]
    terms = {str(k): [str(w) for w in (v or [])] for k, v in terms_raw.items()}
    return groups, terms


def groups_and_terms() -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    return _load(str(bundle_path(GROUPS_FILE)))


def expand_agencies(agencies: Sequence[str]) -> list[str]:
    """Each agency plus every member of a group that holds it (order kept, no repeats)."""
    groups, _ = groups_and_terms()
    out: list[str] = []
    for agency in agencies:
        members = [agency]
        for codes in groups.values():
            if agency in codes:
                members.extend(codes)
        for code in members:
            if code not in out:
                out.append(code)
    return out


def doc_types_named(doc_types: Sequence[str], text: str) -> tuple[list[str], list[str]]:
    """(doc types the text names, doc types dropped). A type without terms is dropped."""
    _, terms = groups_and_terms()
    lowered = text.lower()
    kept: list[str] = []
    dropped: list[str] = []
    for doc_type in doc_types:
        words = terms.get(doc_type, [])
        if any(w.lower() in lowered for w in words if w):
            kept.append(doc_type)
        else:
            dropped.append(doc_type)
    return kept, dropped


def kb_filters(
    *,
    as_of: date,
    include_draft: bool,
    time_query: bool,
    agencies: Sequence[str] | None,
    doc_types: Sequence[str] | None,
    doc_id: str | None,
) -> dict[str, Any]:
    """Neutral filter for VectorSearch.retrieve (keys are kb_metadata field names)."""
    n = ymd_int(as_of)
    conds: list[dict[str, Any]] = [
        {"key": "valid_from", "op": "lte", "value": n},
        {"key": "valid_to", "op": "gt", "value": n},
        {"key": "doc_status", "op": "in", "value": statuses(include_draft)},
    ]
    if time_query:
        conds.append({"key": "version_basis", "op": "ne", "value": COLLECTION_BASIS})
        conds.append({"key": "window_state", "op": "in", "value": list(TIME_QUERY_WINDOWS)})
    if doc_id:
        conds.append({"key": "doc_id", "op": "eq", "value": doc_id})
    elif agencies:
        conds.append({"key": "agency", "op": "in", "value": list(agencies)})
    if doc_types:
        conds.append({"key": "doc_type", "op": "in", "value": list(doc_types)})
    return {"all": conds}


def clear_cache() -> None:
    _load.cache_clear()

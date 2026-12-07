"""tools/spec.py: tool specs from tools/gateway_tools.json, argument checks and size cuts."""

from __future__ import annotations

from typing import Any

import pytest

from rqa_common.errors import ConfigError, InvalidError
from tools import spec


def test_first_phase_tools_and_limits() -> None:
    s = spec.specs()
    assert tuple(s) == spec.ALL_TOOLS  # the 1st-phase 3 first, then the 7 of Q13 (prompt cache)
    assert tuple(s)[:3] == spec.FIRST_PHASE_TOOLS
    assert (s["search_clauses"].max_items, s["search_clauses"].max_chars) == (5, 6000)
    assert (s["get_clause"].max_items, s["get_clause"].max_chars) == (1, 8000)
    assert (s["revision_chain"].max_items, s["revision_chain"].max_chars) == (20, 4000)
    assert s["search_clauses"].gateway_name == "rqa-tools-search___search_clauses"
    assert s["revision_chain"].gateway_name == "rqa-tools-graph___revision_chain"


def test_drop_unknown_keeps_schema_keys_only() -> None:
    args = {
        "query": "q",
        "valid_to": 0,  # an LLM trying to change the window
        "doc_status": "draft",
        "filter": {"agency": ["MFDS"], "window_state": "x"},
        "lang": None,
    }
    assert spec.drop_unknown("search_clauses", args) == {
        "query": "q",
        "filter": {"agency": ["MFDS"]},
    }


@pytest.mark.parametrize(
    ("args", "field"),
    [
        ({"query": "q", "top_k": 11}, "top_k"),
        ({"query": "q", "top_k": 0}, "top_k"),
        ({"query": "q", "offset": -1}, "offset"),
        ({"query": "q", "as_of": "2024/01/01"}, "as_of"),
        ({"query": "q", "kb": "other"}, "kb"),
        ({}, "(arguments)"),
    ],
)
def test_check_args_names_the_field(args: dict[str, Any], field: str) -> None:
    with pytest.raises(InvalidError) as info:
        spec.check_args("search_clauses", args)
    assert field in info.value.message


def test_unknown_tool_is_invalid() -> None:
    with pytest.raises(InvalidError):
        spec.spec("drop_table")


def test_truncate_by_items_and_chars() -> None:
    items = [{"clause_ver_id": str(i), "excerpt": "x" * 100} for i in range(8)]
    out = spec.truncate("search_clauses", {"items": items}, "items", offset=2)
    assert len(out["items"]) == 5
    assert (out["truncated"], out["next_offset"]) == (True, 7)
    big = [{"clause_ver_id": str(i), "excerpt": "y" * 2500} for i in range(4)]
    out = spec.truncate("search_clauses", {"items": big}, "items")
    assert len(out["items"]) == 2  # 6,000 characters of JSON
    assert out["next_offset"] == 2
    small = spec.truncate("revision_chain", {"steps": [{"a": 1}]}, "steps")
    assert (small["truncated"], small["next_offset"]) == (False, None)
    assert spec.text_chars("get_clause", {"clause": {"text": ""}}) > 7000


def test_parse_specs_rejects_bad_files() -> None:
    with pytest.raises(ConfigError):
        spec.parse_specs({"tools": [{"name": "x"}]})
    with pytest.raises(ConfigError):
        spec.parse_specs([])
    one = spec.specs()["get_clause"]
    raw = {
        "name": one.name,
        "target": one.target,
        "description": one.description,
        "inputSchema": dict(one.input_schema),
        "output_schema": one.output_schema,
        "max_items": 1,
        "max_chars": 10,
    }
    with pytest.raises(ConfigError):
        spec.parse_specs({"tools": [raw, raw]})


def test_q13_targets_split_five_and_five() -> None:
    search = [x.name for x in spec.for_target("rqa-tools-search")]
    graph = [x.name for x in spec.for_target("rqa-tools-graph")]
    assert search == [
        "search_clauses",
        "get_clause",
        "get_revision_history",
        "compare_versions",
        "list_sources",
    ]
    assert graph == [
        "revision_chain",
        "describe_graph",
        "find_anchor",
        "graph_neighbors",
        "traverse",
    ]
    with pytest.raises(InvalidError):
        spec.for_target("rqa-tools-other")


def test_split_gateway_name() -> None:
    assert spec.split_gateway_name("rqa-tools-graph___traverse") == ("rqa-tools-graph", "traverse")
    assert spec.split_gateway_name("list_sources") == ("", "list_sources")
    with pytest.raises(InvalidError, match="not behind"):
        spec.split_gateway_name("rqa-tools-search___traverse")
    with pytest.raises(InvalidError, match="unknown tool"):
        spec.split_gateway_name("rqa-tools-search___drop_table")


def test_parse_specs_rejects_an_unknown_target() -> None:
    one = {
        "name": "x",
        "target": "rqa-tools-other",
        "description": "d",
        "inputSchema": {"type": "object", "properties": {}},
        "output_schema": "o",
        "max_items": 1,
        "max_chars": 10,
    }
    with pytest.raises(ConfigError, match="unknown target"):
        spec.parse_specs({"tools": [one]})

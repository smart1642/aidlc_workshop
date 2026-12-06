"""Tool input schemas in tools/gateway_tools.json (05-contracts.md 8 · 10.1, D-027 · D-109).

Names and inputs are add-only: a tool or an input property in the baseline below may not go
away, its type may not change and `required` may not change. New optional inputs are fine.
"""

from __future__ import annotations

from typing import Any

import pytest

from tests.unit.helpers import CONTRACTS, REPO_ROOT, load_json

jsonschema = pytest.importorskip("jsonschema")
compat = pytest.importorskip("tests.unit.contracts.test_compat").cc

SPEC = load_json(REPO_ROOT / "tools/gateway_tools.json")
TOOLS = {t["name"]: t for t in SPEC["tools"]}
LABELS = (
    "[When to use]",
    "[Call first]",
    "[Fields for the answer]",
    "[Continue reading]",
    "[Zero results / errors]",
    "[Do not invent]",
)
DATE = {"type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"}
# 1.0 baseline of the inputs (05-contracts.md 8.2): the frozen part.
BASELINE: dict[str, dict[str, Any]] = {
    "search_clauses": {
        "type": "object",
        "required": ["query"],
        "properties": {
            "query": {"type": "string"},
            "lang": {"enum": ["ko", "en"]},
            "filter": {
                "type": "object",
                "properties": {
                    "agency": {"type": "array", "items": {"type": "string"}},
                    "doc_type": {"type": "array", "items": {"type": "string"}},
                },
            },
            "include_draft": {"type": "boolean"},
            "doc_id": {"type": "string"},
            "as_of": DATE,
            "top_k": {"type": "integer"},
            "offset": {"type": "integer"},
            "kb": {"enum": ["main", "compare"]},
        },
    },
    "get_clause": {
        "type": "object",
        "properties": {
            "clause_ver_id": {"type": "string"},
            "clause_key": {"type": "string"},
            "as_of": DATE,
            "offset": {"type": "integer"},
        },
    },
    "revision_chain": {
        "type": "object",
        "required": ["clause_key"],
        "properties": {
            "clause_key": {"type": "string"},
            "as_of": DATE,
            "offset": {"type": "integer"},
        },
    },
}
OUTPUT_LIMITS = {"search_clauses": (5, 6000), "get_clause": (1, 8000), "revision_chain": (20, 4000)}
# Q13 (05-contracts.md 8.3): the 7 tools of the 2nd phase and their required inputs (1.0).
Q13_REQUIRED = {
    "get_revision_history": ["doc_id"],
    "compare_versions": ["from_ver", "to_ver"],
    "list_sources": [],
    "describe_graph": [],
    "find_anchor": ["text"],
    "graph_neighbors": ["node_id"],
    "traverse": ["from_label", "to_label", "anchor_id"],
}
Q13_INPUTS = {
    "get_revision_history": {"doc_id", "from", "to"},
    "compare_versions": {"clause_key", "doc_id", "from_ver", "to_ver"},
    "list_sources": {"agency"},
    "describe_graph": {"label"},
    "find_anchor": {"text", "label"},
    "graph_neighbors": {"node_id", "rel_types", "direction", "depth", "as_of"},
    "traverse": {"from_label", "to_label", "anchor_id", "as_of"},
}


def test_tool_names_are_fixed() -> None:
    assert set(BASELINE) <= set(TOOLS)
    names = [t["name"] for t in SPEC["tools"]]
    assert names == [*BASELINE, *Q13_REQUIRED]  # fixed order (prompt cache)


@pytest.mark.parametrize("name", sorted(Q13_REQUIRED))
def test_q13_inputs_follow_the_contract(name: str) -> None:
    schema = TOOLS[name]["inputSchema"]
    assert sorted(schema.get("required", [])) == sorted(Q13_REQUIRED[name])
    assert Q13_INPUTS[name] <= set(schema["properties"])  # the 05 8.3 inputs (+ offset)


def test_graph_neighbors_depth_is_two_at_most() -> None:
    validator = jsonschema.Draft202012Validator(TOOLS["graph_neighbors"]["inputSchema"])
    assert validator.is_valid({"node_id": "Agency:MFDS", "depth": 2})
    assert not validator.is_valid({"node_id": "Agency:MFDS", "depth": 3})


@pytest.mark.parametrize("name", sorted(TOOLS))
def test_input_schema_is_valid_and_compatible(name: str) -> None:
    schema = TOOLS[name]["inputSchema"]
    jsonschema.Draft202012Validator.check_schema(schema)
    assert schema["type"] == "object"
    if name in BASELINE:
        assert compat.compare(BASELINE[name], schema) == []
    assert all("enum" in p or "type" in p for p in schema["properties"].values())


@pytest.mark.parametrize("name", sorted(TOOLS))
def test_description_follows_the_six_item_frame(name: str) -> None:
    text = TOOLS[name]["description"]
    positions = [text.find(label) for label in LABELS]
    assert all(p >= 0 for p in positions), name
    assert positions == sorted(positions), name + ": labels out of order"


@pytest.mark.parametrize("name", sorted(TOOLS))
def test_output_schema_and_limits(name: str) -> None:
    tool = TOOLS[name]
    assert tool["output_schema"] == "contracts/tool_outputs/" + name + ".schema.json"
    assert (REPO_ROOT / tool["output_schema"]).is_file()
    assert tool["target"] in ("rqa-tools-search", "rqa-tools-graph")
    if name in OUTPUT_LIMITS:
        assert (tool["max_items"], tool["max_chars"]) == OUTPUT_LIMITS[name]
    out = load_json(CONTRACTS / ("tool_outputs/" + name + ".schema.json"))
    for common in ("not_confirmed", "truncated", "next_offset"):
        assert common in out["properties"], name + " output lacks " + common


def test_compare_catches_a_dropped_or_retyped_input() -> None:
    broken = {**BASELINE["revision_chain"], "properties": {"clause_key": {"type": "integer"}}}
    found = compat.compare(BASELINE["revision_chain"], broken)
    assert any("type changed" in f for f in found)
    assert any("as_of: property dropped" in f for f in found)


def test_q11_query_translated_is_an_optional_string() -> None:
    schema = TOOLS["search_clauses"]["inputSchema"]
    assert schema["properties"]["query_translated"]["type"] == "string"
    assert "query_translated" not in schema["required"]
    validator = jsonschema.Draft202012Validator(schema)
    assert validator.is_valid({"query": "q", "query_translated": "번역"})
    assert not validator.is_valid({"query": "q", "query_translated": ""})

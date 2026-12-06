"""tools/graph/explore.py on fake rows: describe_graph · find_anchor · graph_neighbors · traverse
(contract shape, disabled labels -> 0 rows, depth limit, INVALID). SQL itself: test_q13_pg.py."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from rqa_common.adapters.fake import FakeSql
from rqa_common.errors import InvalidError
from tests.unit.helpers import REPO_ROOT, load_json
from tests.unit.tools.rows import KEY
from tools.common import ToolDeps
from tools.graph import explore as X
from tools.run import call_tool, check_limits

jsonschema = pytest.importorskip("jsonschema")

TODAY = date(2026, 12, 6)
A1, A2 = "Clause:" + KEY + "@2021-03-01", "Clause:" + KEY + "@2024-08-01"
E1 = "SUPERSEDES:" + A2 + ">" + A1
PRESENCE: dict[str, Any] = {
    "schema_version": "1.0",
    "generated_at": "2026-12-04T09:00:00Z",
    "run_id": "ingest-2026-12-04",
    "nodes": {"Regulation": 2, "RegulationVersion": 3, "Clause": 10, "Agency": 2, "Topic": 4},
    "edges": {"HAS_VERSION": 3, "HAS_CLAUSE": 10, "SUPERSEDES": 4, "ISSUED_BY": 2, "ABOUT": 5},
    "degree_max": {"SUPERSEDES": {"out": 1, "in": 1}},
    "props": {"Clause": ["clause_key", "number"]},
}


def _valid(name: str, result: dict[str, Any]) -> None:
    schema = load_json(REPO_ROOT / "contracts" / "tool_outputs" / (name + ".schema.json"))
    jsonschema.validate(result, schema)


def _deps(sql: FakeSql, presence: dict[str, Any] | None = PRESENCE) -> ToolDeps:
    return ToolDeps(sql=sql, today=lambda: TODAY, presence=lambda: presence)


def _clause_node(nid: str, vf: int, vt: int) -> dict[str, Any]:
    return {
        "id": nid,
        "label": "Clause",
        "props": '{"clause_key": "' + KEY + '", "number": "제12조의2"}',  # Data API: JSON text
        "valid_from": vf,
        "valid_to": vt,
        "doc_status": "final",
    }


# --- describe_graph ----------------------------------------------------------------------------


def test_describe_graph_map_and_card() -> None:
    out = X.describe_graph(_deps(FakeSql()), {})
    _valid("describe_graph", out)
    assert "Clause" in out["map"]
    assert "Topic" not in out["map"]
    assert out["run_id"] == "ingest-2026-12-04"
    assert out["not_confirmed"] is False
    card = X.describe_graph(_deps(FakeSql()), {"label": "Clause"})
    _valid("describe_graph", card)
    edges = {(e["edge"], e["direction"]) for e in card["card"]["edges"]}
    assert ("SUPERSEDES", "out") in edges
    assert ("ABOUT", "out") not in edges
    assert card["card"]["props"] == ["clause_key", "number"]


def test_describe_graph_disabled_label_and_no_presence() -> None:
    topic = X.describe_graph(_deps(FakeSql()), {"label": "Topic"})
    assert topic["not_confirmed"] is True
    assert topic["card"]["enabled"] is False
    bare = X.describe_graph(_deps(FakeSql(), None), {})
    assert bare["not_confirmed"] is True
    assert bare["run_id"] is None
    with pytest.raises(InvalidError):
        X.describe_graph(_deps(FakeSql()), {"label": "Article"})


def test_tbox_cache_follows_the_presence_stamp() -> None:
    first, _ = X.tbox_now(_deps(FakeSql()))
    again, _ = X.tbox_now(_deps(FakeSql()))
    assert first is again
    newer, _ = X.tbox_now(_deps(FakeSql(), dict(PRESENCE, run_id="ingest-2026-12-05")))
    assert newer is not first


# --- find_anchor -------------------------------------------------------------------------------


def test_find_anchor_vocab_and_props() -> None:
    rows: list[dict[str, Any]] = [
        {"id": "Agency:MFDS", "label": "Agency", "props": {"code": "MFDS", "name": "식약처"},
         "doc_status": None, "valid_from": None, "valid_to": None},
        {"id": A1, "label": "Clause", "props": {"clause_key": KEY}, "doc_status": "final",
         "valid_from": 20210301, "valid_to": 20240801},
        {"id": "Topic:deviation", "label": "Topic", "props": {"slug": "deviation"},
         "doc_status": None, "valid_from": None, "valid_to": None},
    ]  # fmt: skip
    sql = FakeSql().on_query("FROM kg.node n", rows)
    out = X.find_anchor(_deps(sql), {"text": "식약처"})
    _valid("find_anchor", out)
    first, second = out["candidates"]  # Topic is disabled and left out
    assert (first["node_id"], first["match"], first["score"]) == ("Agency:MFDS", "vocab", 1.0)
    assert first["name"] == "식약처"  # NAME_KEYS: name before code
    assert (second["match"], second["valid_to"]) == ("props", "2024-08-01")
    assert "Agency:MFDS" in sql.calls[0].args["params"]["node_ids"]


def test_find_anchor_zero_rows_disabled_label_and_bad_text() -> None:
    out = X.find_anchor(_deps(FakeSql().on_query("FROM kg.node n", [])), {"text": "없는 것"})
    _valid("find_anchor", out)
    assert out["candidates"] == []
    assert out["not_confirmed"] is True
    sql = FakeSql()
    topic = X.find_anchor(_deps(sql), {"text": "일탈", "label": "Topic"})
    assert topic["not_confirmed"] is True
    assert sql.calls == []
    with pytest.raises(InvalidError):
        X.find_anchor(_deps(sql), {"text": " "})


# --- graph_neighbors ---------------------------------------------------------------------------


def _neighbor_row(**over: Any) -> dict[str, Any]:
    row = {
        "edge_id": E1,
        "label": "SUPERSEDES",
        "src": A2,
        "dst": A1,
        "confidence": 0.95,
        "evidence": "rule:same_number",
        "dir": "out",
        "depth": 1,
        "node_id": A1,
        "node_label": "Clause",
        "node_props": {"clause_key": KEY},
        "valid_from": 20210301,
        "valid_to": 20240801,
        "doc_status": "final",
    }
    row.update(over)
    return row


def test_graph_neighbors_rows() -> None:
    sql = FakeSql().on_query("WITH RECURSIVE walk", [_neighbor_row()])
    out = X.graph_neighbors(_deps(sql), {"node_id": A2, "direction": "out", "as_of": "2025-01-01"})
    _valid("graph_neighbors", out)
    assert out["edges"][0]["draft"] is False
    assert out["edges"][0]["depth"] == 1
    assert out["nodes"][0]["valid_to"] == "2024-08-01"
    assert out["as_of"] == "2025-01-01"
    params = sql.calls[0].args["params"]
    assert "ABOUT" not in params["labels"]
    assert params["depth"] == 1


def test_graph_neighbors_disabled_and_empty() -> None:
    sql = FakeSql()
    about = X.graph_neighbors(_deps(sql), {"node_id": A2, "rel_types": ["ABOUT", "REFERENCES"]})
    assert about["not_confirmed"] is True
    assert sql.calls == []
    topic = X.graph_neighbors(_deps(sql), {"node_id": "Topic:deviation"})
    assert topic["not_confirmed"] is True
    none = X.graph_neighbors(_deps(FakeSql().on_query("WITH RECURSIVE", [])), {"node_id": A2})
    _valid("graph_neighbors", none)
    assert none["not_confirmed"] is True
    assert none["edges"] == []


@pytest.mark.parametrize(
    "args",
    [
        {"node_id": A2, "depth": 3},
        {"node_id": A2, "depth": 0},
        {"node_id": A2, "depth": True},
        {"node_id": A2, "direction": "sideways"},
        {"node_id": "nope"},
        {"node_id": A2, "rel_types": "SUPERSEDES"},
        {"node_id": A2, "rel_types": ["NO_SUCH_EDGE"]},
    ],
)
def test_graph_neighbors_rejects(args: dict[str, Any]) -> None:
    with pytest.raises(InvalidError):
        X.graph_neighbors(_deps(FakeSql()), args)


def test_depth_three_is_refused_before_the_schema_and_the_sql() -> None:
    """L03 defence: depth > 2 is INVALID in check_limits whoever calls (Cedar P3 again)."""
    with pytest.raises(InvalidError) as e:
        check_limits("graph_neighbors", {"node_id": A2, "depth": 3})
    assert e.value.hint == "depth는 2 이하"
    sql = FakeSql()
    env = call_tool("graph_neighbors", {"node_id": A2, "depth": 3}, _deps(sql))
    assert env["error"]["code"] == "INVALID"
    assert sql.calls == []


def test_prune_neighbors_keeps_touched_nodes() -> None:
    result = {"edges": [{"src": A2, "dst": A1}], "nodes": [{"id": A1}, {"id": "Clause:x@1"}]}
    assert X.prune_neighbors(result)["nodes"] == [{"id": A1}]


# --- traverse ----------------------------------------------------------------------------------


def _traverse_sql() -> FakeSql:
    return (
        FakeSql()
        .on_query("n0.id AS n0", [{"n0": A2, "n1": A1, "e1": E1}])
        .on_query("FROM kg.node n WHERE n.id = ANY", [_clause_node(A2, 20240801, 99991231),
                                                       _clause_node(A1, 20210301, 20240801)])
        .on_query("FROM kg.edge e WHERE e.id = ANY", [{"id": E1, "label": "SUPERSEDES", "src": A2,
                                                       "dst": A1, "confidence": 0.95,
                                                       "evidence": None}])
    )  # fmt: skip


def test_traverse_paths() -> None:
    sql = _traverse_sql()
    out = X.traverse(_deps(sql), {"from_label": "Clause", "to_label": "Clause", "anchor_id": A2})
    _valid("traverse", out)
    assert "SUPERSEDES:out:Clause" in [r[0] for r in out["routes"]]
    path = out["paths"][0]
    assert [n["id"] for n in path["nodes"]] == [A2, A1]
    assert path["nodes"][0]["props"]["number"] == "제12조의2"
    assert path["edges"][0]["confidence"] == 0.95


def test_traverse_no_route_and_vanished_rows() -> None:
    sql = FakeSql()
    none = X.traverse(
        _deps(sql), {"from_label": "Agency", "to_label": "Clause", "anchor_id": "Agency:MFDS"}
    )
    _valid("traverse", none)
    assert none["routes"] == []
    assert none["not_confirmed"] is True
    gone = (
        FakeSql()
        .on_query("n0.id AS n0", [{"n0": A2, "n1": A1, "e1": E1}])
        .on_query("kg.node n WHERE n.id = ANY", [])
        .on_query("kg.edge e WHERE e.id = ANY", [])
    )
    out = X.traverse(_deps(gone), {"from_label": "Clause", "to_label": "Clause", "anchor_id": A2})
    assert out["paths"] == []
    assert out["not_confirmed"] is True


@pytest.mark.parametrize(
    "args",
    [
        {"from_label": "Clause", "to_label": "Clause", "anchor_id": "Agency:MFDS"},
        {"from_label": "Clause", "to_label": "Article", "anchor_id": A2},
        {"to_label": "Clause", "anchor_id": A2},
        {"from_label": "Clause", "to_label": "Clause"},
    ],
)
def test_traverse_rejects(args: dict[str, Any]) -> None:
    with pytest.raises(InvalidError):
        X.traverse(_deps(FakeSql()), args)

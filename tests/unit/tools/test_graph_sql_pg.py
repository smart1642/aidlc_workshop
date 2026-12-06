"""kg/graph_sql.py on PostgreSQL (marker pg), read as rqa_readonly: draft edges never come back,
the far node follows the edge's asOf, REFERENCES is re-resolved through `dst_clause_key` (D-080),
a path JOIN chain and an anchor lookup. Rows are invented."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from kg import graph_sql as G
from kg import tbox
from tests.unit.glue.conftest import db as db
from tests.unit.tools.rows import KEY, clause_row
from tests.unit.tools.test_tools_pg import _clause

pytestmark = pytest.mark.pg
T = tbox.load()
KEY_B = "MFDS/MFDS-GMP-REG/제20조"
A1, A2 = "Clause:" + KEY + "@2019-01-01", "Clause:" + KEY + "@2024-08-01"
B1 = "Clause:" + KEY_B + "@2019-01-01"
TOPIC = "Topic:deviation"
TODAY, OLD = 20261206, 20200101


def _node(db: Any, nid: str, label: str, props: dict[str, Any]) -> None:
    db.execute(
        "INSERT INTO kg.node (id, label, props, valid_from, valid_to, doc_status, run_id)"
        " VALUES (:id, :label, :props, 0, 99991231, 'final', 'run-test')",
        {"id": nid, "label": label, "props": props},
    )


def _edge(db: Any, label: str, src: str, dst: str, **kw: Any) -> None:
    db.execute(
        "INSERT INTO kg.edge (id, label, src, dst, props, how, confidence, draft, run_id)"
        " VALUES (:id, :label, :src, :dst, :props, 'rule', :conf, :draft, 'run-test')",
        {
            "id": label + ":" + src + ">" + dst,
            "label": label,
            "src": src,
            "dst": dst,
            "props": kw.get("props", {}),
            "conf": kw.get("conf", 0.9),
            "draft": kw.get("draft", False),
        },
    )


@pytest.fixture
def graph_db(db: Any) -> Iterator[Any]:
    _clause(
        db, clause_row("2019-01-01", valid_from=20190101, valid_to=20240801, window_state="closed")
    )
    _clause(db, clause_row("2024-08-01"))
    _clause(db, clause_row("2019-01-01", key=KEY_B, valid_from=20190101, number="제20조"))
    _node(db, TOPIC, "Topic", {"slug": "deviation", "name": "일탈"})
    _node(db, "Agency:MFDS", "Agency", {"code": "MFDS", "name": "식품의약품안전처"})
    _edge(db, "SUPERSEDES", A2, A1)
    _edge(db, "ABOUT", A2, TOPIC, conf=0.8)
    _edge(db, "ABOUT", A1, TOPIC, conf=0.5, draft=True)
    _edge(db, "REFERENCES", B1, A1, props={"dst_clause_key": KEY}, conf=0.85)
    db.execute("RESET ROLE")
    db.execute("SET ROLE rqa_readonly")
    yield db
    db.execute("RESET ROLE")
    db.execute("SET ROLE rqa_etl")


def _run(db: Any, built: tuple[str, dict[str, Any]]) -> list[dict[str, Any]]:
    return [dict(r) for r in db.query(*built)]


def test_today_neighbors_skip_draft_edges(graph_db: Any) -> None:
    rows = _run(graph_db, G.neighbors_sql(T, A2, None, "out", 1, TODAY))
    assert {(r["label"], r["node_id"]) for r in rows} == {("SUPERSEDES", A1), ("ABOUT", TOPIC)}
    from_old = _run(graph_db, G.neighbors_sql(T, A1, ["ABOUT"], "out", 1, TODAY))
    assert from_old == []  # the only ABOUT of the old version is a draft


def test_about_in_follows_the_clause_window(graph_db: Any) -> None:
    now = _run(graph_db, G.neighbors_sql(T, TOPIC, ["ABOUT"], "in", 1, TODAY))
    assert [r["node_id"] for r in now] == [A2]
    assert _run(graph_db, G.neighbors_sql(T, TOPIC, ["ABOUT"], "in", 1, OLD)) == []


def test_references_reresolve_to_the_version_valid_on_as_of(graph_db: Any) -> None:
    now = _run(graph_db, G.neighbors_sql(T, B1, ["REFERENCES"], "out", 1, TODAY))
    assert [r["node_id"] for r in now] == [A2]
    old = _run(graph_db, G.neighbors_sql(T, B1, ["REFERENCES"], "out", 1, OLD))
    assert [r["node_id"] for r in old] == [A1]
    two = _run(graph_db, G.neighbors_sql(T, B1, ["REFERENCES", "ABOUT"], "both", 2, TODAY))
    assert {r["node_id"] for r in two} == {A2, TOPIC}


def test_path_and_anchor(graph_db: Any) -> None:
    route = [("REFERENCES", "out", "Clause"), ("ABOUT", "out", "Topic")]
    rows = _run(graph_db, G.path_sql(T, route, B1, TODAY))
    assert [(r["n1"], r["n2"]) for r in rows] == [(A2, TOPIC)]
    found = _run(graph_db, G.find_anchor_sql([{"code": "MFDS"}], label="Agency"))
    assert [r["id"] for r in found] == ["Agency:MFDS"]
    assert _run(graph_db, G.find_anchor_sql([{"code": "FDA"}])) == []

"""kg/graph_sql.py: fixed strings + named parameters only (08-graph.md 8.2, KG-06)."""

from __future__ import annotations

import re

import pytest

from kg import graph_sql as G
from kg import ids as kid
from kg import tbox
from kg.tests.test_tbox import PRESENCE
from rqa_common.errors import InvalidError

pytestmark = pytest.mark.py39

T = tbox.load()
CLAUSE = "Clause:MFDS/MFDS-GMP-REG/제12조@2024-08-01"
NODE_ALIAS_RE = re.compile(r"kg\.node (\w+)")


def _every_node_alias_is_in_source(sql: str) -> None:
    aliases = NODE_ALIAS_RE.findall(sql)
    assert aliases
    for alias in aliases:
        assert alias + ".in_source" in sql, alias


def test_common_where_modes() -> None:
    at = G.common_where("n", ":as_of", "at")
    assert at == (
        "(n.doc_status = 'final' AND n.in_source AND n.valid_from <= :as_of"
        " AND n.valid_to > :as_of)"
    )
    assert "valid_to" not in G.common_where("n", ":as_of", "upto")
    assert G.common_where("n", ":as_of", "status") == "(n.doc_status = 'final' AND n.in_source)"
    assert G.common_where("n", ":as_of", "anchor") == "(n.in_source)"


def test_common_where_strict_and_meta() -> None:
    strict = G.common_where("n", ":as_of", "at", strict=True)
    assert "props->>'window_state') IS NULL" in strict  # timeless nodes pass
    assert "n.valid_from <> 10000101" in strict
    # strict changes nothing for modes without a time condition
    assert G.common_where("n", ":as_of", "status", strict=True) == G.common_where(
        "n", ":as_of", "status"
    )
    meta = G.common_where("m", ":as_of", "at", strict=True, table="meta")
    assert "in_source" not in meta
    assert "m.window_state IN ('closed', 'open')" in meta
    assert "m.doc_status <> 'invalid'" in meta


@pytest.mark.parametrize(
    ("alias", "as_of", "mode", "table"),
    [
        ("n; DROP", ":as_of", "at", "node"),
        ("n", "20260101", "at", "node"),
        ("n", ":as_of", "sometime", "node"),
        ("n", ":as_of", "at", "edge"),
    ],
)
def test_common_where_refuses_bad_input(alias: str, as_of: str, mode: str, table: str) -> None:
    with pytest.raises(InvalidError):
        G.common_where(alias, as_of, mode, table=table)


def test_edge_where() -> None:
    assert G.edge_where("e") == "(e.in_source AND NOT e.draft)"
    with pytest.raises(InvalidError):
        G.edge_where("E")


def test_far_mode_follows_the_edge_as_of() -> None:
    assert G.far_mode(T, kid.HAS_CLAUSE, "out") == "at"  # asOf dst
    assert G.far_mode(T, kid.HAS_CLAUSE, "in") == "status"
    assert G.far_mode(T, kid.SUPERSEDES, "out") == "status"  # asOf none
    assert G.far_mode(T, kid.ABOUT, "in") == "at"  # asOf src
    assert G.far_mode(T, kid.ABOUT, "out") == "status"


def test_neighbors_sql_shape_and_params() -> None:
    sql, params = G.neighbors_sql(T, CLAUSE, [kid.SUPERSEDES, kid.ABOUT], "both", 2, 20261206)
    _every_node_alias_is_in_source(sql)
    assert sql.count("FROM walk w JOIN kg.edge") == 1  # one recursive reference
    assert params["labels"] == [kid.SUPERSEDES, kid.ABOUT]
    assert params["status_out"] == [kid.SUPERSEDES, kid.ABOUT]
    assert params["at_in"] == [kid.ABOUT]
    assert params["max_edges"] == T.defaults["neighborsMaxEdges"]
    assert CLAUSE not in sql  # values never enter the string
    for name in re.findall(r":([a-z_]+)", sql):
        assert name in params, name


def test_neighbors_sql_references_resolve_through_the_key() -> None:
    sql, _ = G.neighbors_sql(T, CLAUSE, [kid.REFERENCES], "out", 1, 20261206)
    assert "props->>'dst_clause_key'" in sql
    sql_in, _ = G.neighbors_sql(T, CLAUSE, [kid.REFERENCES], "in", 1, 20261206)
    assert "dst_clause_key" not in sql_in
    _, every = G.neighbors_sql(T, CLAUSE, None, "out", 1, 20261206)
    assert set(every["labels"]) == set(kid.ALL_EDGE_LABELS)


@pytest.mark.parametrize(
    ("node", "rels", "direction", "depth"),
    [
        ("Nope:x", None, "out", 1),
        (CLAUSE, ["LIKES"], "out", 1),
        (CLAUSE, None, "sideways", 1),
        (CLAUSE, None, "out", 3),
        (CLAUSE, None, "out", 0),
        (CLAUSE, None, "out", True),
    ],
)
def test_neighbors_sql_refuses(
    node: str, rels: list[str] | None, direction: str, depth: int
) -> None:
    with pytest.raises(InvalidError):
        G.neighbors_sql(T, node, rels, direction, depth, 20261206)


def test_cap_nodes_keeps_order_and_reports_truncation() -> None:
    rows = [{"node_id": n, "edge_id": str(i)} for i, n in enumerate(["a", "b", "a", "c", "b"])]
    kept, truncated = G.cap_nodes(rows, 2)
    assert [r["edge_id"] for r in kept] == ["0", "1", "2", "4"]
    assert truncated is True
    kept_all, cut = G.cap_nodes(rows, 3)
    assert len(kept_all) == 5
    assert cut is False
    assert G.cap_nodes([], 1) == ([], False)


def test_path_sql_along_a_route() -> None:
    first = tbox.load(presence=PRESENCE).routes(kid.REGULATION, kid.REGULATION_VERSION)[0]
    route = [*first, (kid.HAS_CLAUSE, "out", kid.CLAUSE)]
    sql, params = G.path_sql(T, route, "Regulation:MFDS-GMP-REG", 20261206)
    _every_node_alias_is_in_source(sql)
    assert params["l1"] == route[0][0]
    assert "n0.id = :anchor_id" in sql
    assert "(n0.in_source)" in sql  # the anchor is found even when repealed
    assert sql.endswith("LIMIT :max_rows")
    assert params["a2"] == kid.CLAUSE
    # HAS_CLAUSE hangs its window on the clause (asOf dst): the far clause is in `at` mode
    assert "n2.valid_to > :as_of" in sql
    assert "n1.valid_to > :as_of" in sql  # HAS_VERSION is asOf dst too


def test_path_sql_refuses_bad_routes() -> None:
    with pytest.raises(InvalidError):
        G.path_sql(T, [], CLAUSE, 20261206)
    too_long = [(kid.SUPERSEDES, "out", kid.CLAUSE)] * (T.defaults["hopLimit"] + 1)
    with pytest.raises(InvalidError):
        G.path_sql(T, too_long, CLAUSE, 20261206)
    with pytest.raises(InvalidError):
        G.path_sql(T, [(kid.SUPERSEDES, "up", kid.CLAUSE)], CLAUSE, 20261206)


def test_revision_chain_sql_keeps_the_08_section_6_conditions() -> None:
    sql, params = G.revision_chain_sql("MFDS/X/1", 20261206, True, 20)
    assert params == {"clause_key": "MFDS/X/1", "as_of": 20261206, "strict": True, "max_depth": 20}
    assert "e.label = 'SUPERSEDES' AND (e.in_source AND NOT e.draft)" in sql
    assert "d.label = 'Clause' AND (d.doc_status = 'final' AND d.in_source)" in sql
    _every_node_alias_is_in_source(sql)
    with pytest.raises(InvalidError):
        G.revision_chain_sql(" ", 20261206, False, 20)


def test_find_anchor_sql() -> None:
    sql, params = G.find_anchor_sql([{"code": "MFDS"}], label=kid.AGENCY)
    assert "n.props @> CAST(:t0 AS jsonb)" in sql
    assert params["t0"] == '{"code": "MFDS"}'
    assert params["label"] == kid.AGENCY
    assert "(n.in_source)" in sql
    by_id, p2 = G.find_anchor_sql([], node_ids=["Agency:MFDS"])
    assert "ANY(CAST(:node_ids AS text[]))" in by_id
    assert p2["node_ids"] == ["Agency:MFDS"]


@pytest.mark.parametrize(
    ("terms", "label", "ids"),
    [([], None, ()), ([{}], None, ()), ([{"a": 1}], "Nope", ()), ([], None, ["Bad"])],
)
def test_find_anchor_sql_refuses(
    terms: list[dict[str, int]], label: str | None, ids: tuple[str, ...]
) -> None:
    with pytest.raises(InvalidError):
        G.find_anchor_sql(terms, label=label, node_ids=ids)

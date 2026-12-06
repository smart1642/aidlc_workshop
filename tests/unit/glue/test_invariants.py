"""glue/invariants.py checks (07-parse-ingest-kb.md 10, 08-graph.md 10.3)."""

from __future__ import annotations

import dataclasses

import pytest

from glue import abox_load as A
from glue import clause_rows as R
from glue import curated_build as C
from glue import invariants as I
from glue import windows as W
from tests.unit.glue.temporal import NAMES, STABILITY, plan_for

pytestmark = pytest.mark.py39


def built(name: str) -> tuple:  # type: ignore[type-arg]
    plan = plan_for(name)
    rows = R.clause_rows(plan, "run")
    graph = A.build_graph(plan, "run", STABILITY)
    curated = [f.clause_ver_id for f in C.build_files(plan)]
    return plan, rows, graph, curated


@pytest.mark.parametrize("name", NAMES)
def test_built_lists_have_no_problems(name: str) -> None:
    plan, rows, graph, curated = built(name)
    assert I.all_problems(plan, rows, graph.nodes, graph.edges, curated) == []


def test_overlapping_versions_and_two_currents() -> None:
    plan = plan_for("insert_middle")
    first = plan.versions[0].version_id
    plan.vwin[first] = dataclasses.replace(plan.vwin[first], valid_to=W.VALID_TO_OPEN)
    problems = I.window_problems(plan)
    assert any(p.startswith("version windows overlap") for p in problems)
    assert any(p.startswith("current final versions: 2 != 1") for p in problems)


def test_clause_hole_and_overlap() -> None:
    plan = plan_for("insert_middle")
    v1, v2 = plan.versions[0], plan.versions[1]
    key = str(v1.clauses[0]["clause_key"])
    w = plan.cwin[(key, v1.version_id)]
    plan.cwin[(key, v1.version_id)] = dataclasses.replace(w, valid_to=w.valid_to - 1)
    assert "clause windows leave a hole: " + key in I.window_problems(plan)
    plan.cwin[(key, v1.version_id)] = dataclasses.replace(w, valid_to=w.valid_to + 1)
    assert "clause windows overlap: " + key in I.window_problems(plan)
    assert v2.version_id


def test_collection_start_is_flagged() -> None:
    plan = plan_for("collection_basis")
    coll = next(v for v in plan.finals() if v.version_basis == "collection")
    plan.vwin[coll.version_id] = dataclasses.replace(
        plan.vwin[coll.version_id], valid_from=20261207
    )
    assert "collection date used as a start: " + coll.version_id in I.window_problems(plan)


def test_chain_problems() -> None:
    plan, _, graph, _ = built("insert_middle")
    sup = [e for e in graph.edges if e["label"] == "SUPERSEDES"]
    loop = dict(sup[0], dst=sup[0]["src"])
    twice = dict(sup[0], dst="Clause:other")
    back = dict(
        sup[1],
        props=dict(
            sup[1]["props"], to_ver=sup[1]["props"]["from_ver"], from_ver=sup[1]["props"]["to_ver"]
        ),
    )
    cycle = [dict(sup[0], src="a", dst="b"), dict(sup[0], src="b", dst="a")]
    problems = I.chain_problems(plan, [loop, sup[0], twice, back, *cycle])
    assert any(p.startswith("SUPERSEDES self loop") for p in problems)
    assert any(p.startswith("more than one SUPERSEDES") for p in problems)
    assert any(p.startswith("SUPERSEDES points to a newer") for p in problems)
    assert any(p.startswith("SUPERSEDES cycle") for p in problems)


def test_set_problems_name_the_version() -> None:
    plan, rows, graph, curated = built("insert_middle")
    vid = plan.versions[0].version_id
    problems = I.set_problems(plan, rows[1:], graph.nodes[:-1], curated[2:])
    assert "meta.clause rows differ from clauses.json: " + vid in problems
    assert any(p.startswith("Clause nodes differ") for p in problems)
    assert "curated files differ from clauses.json: " + vid in problems

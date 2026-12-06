"""glue/abox_load.py builders (KG-02) on every time fixture (08-graph.md 4 · 5, 13.3)."""

from __future__ import annotations

from typing import Any

import pytest

from glue import abox_load as A
from glue import invariants
from kg import ids as kid
from tests.unit.glue.temporal import NAMES, STABILITY, plan_for

pytestmark = pytest.mark.py39


def graph(name: str, run: int = -1, run_id: str = "ingest-2026-12-10") -> A.GraphRows:
    return A.build_graph(plan_for(name, run), run_id, STABILITY)


def supersedes(rows: A.GraphRows) -> list[dict[str, Any]]:
    return [e for e in rows.edges if e["label"] == kid.SUPERSEDES]


@pytest.mark.parametrize("name", NAMES)
def test_every_fixture_passes_the_minimum_check_and_invariants(name: str) -> None:
    plan = plan_for(name)
    rows = A.build_graph(plan, "ingest-2026-12-10", STABILITY)
    assert A.minimum_check(rows) == []
    assert invariants.window_problems(plan) == []
    assert invariants.chain_problems(plan, rows.edges) == []


@pytest.mark.parametrize("name", NAMES)
def test_builder_is_deterministic(name: str) -> None:
    a, b = graph(name), graph(name)
    assert [n["id"] for n in a.nodes] == [n["id"] for n in b.nodes]
    assert [e["id"] for e in a.edges] == [e["id"] for e in b.edges]
    assert a.nodes == b.nodes


def test_insert_middle_rebuilds_the_chain_in_version_order() -> None:
    first = {
        (e["props"]["to_ver"], e["props"]["from_ver"])
        for e in supersedes(graph("insert_middle", 0))
    }
    assert first == {("2026-01-01", "2024-01-01")}
    second = {
        (e["props"]["to_ver"], e["props"]["from_ver"])
        for e in supersedes(graph("insert_middle", 1))
    }
    assert second == {("2025-01-01", "2024-01-01"), ("2026-01-01", "2025-01-01")}
    old_ids = {e["id"] for e in supersedes(graph("insert_middle", 0))}
    new_ids = {e["id"] for e in supersedes(graph("insert_middle", 1))}
    assert not old_ids & new_ids  # the v3 -> v1 edges are the ones the close step shuts


def test_same_text_and_skipped_props() -> None:
    edges = supersedes(graph("insert_middle", 1))
    by = {(e["props"]["to_ver"], e["dst"].split("/")[-1].split("@")[0]): e for e in edges}
    assert by[("2025-01-01", "제1조")]["props"]["same_text"] is True
    assert by[("2025-01-01", "제2조")]["props"]["same_text"] is False
    revived = [e for e in supersedes(graph("delete_revive")) if "제3조" in e["src"]]
    assert len(revived) == 1
    assert revived[0]["props"]["skipped"] == 1
    assert revived[0]["props"]["from_ver"] == "2024-01-01"


def test_edge_columns_follow_the_closed_lists() -> None:
    rows = graph("insert_middle", 1)
    for e in rows.edges:
        how, source, evidence = kid.EDGE_RULES[e["label"]]
        assert (e["how"], e["source"], e["evidence"], e["confidence"], e["draft"]) == (
            how,
            source,
            evidence,
            0.95,
            False,
        )
        assert e["props"]["doc_id"] == "KGT-INSERT"
        assert e["id"] == kid.edge_id(e["label"], e["src"], e["dst"], e["source"])
    has_clause = [e for e in rows.edges if e["label"] == kid.HAS_CLAUSE]
    assert sorted({e["props"]["order"] for e in has_clause}) == [0, 1]


def test_supersedes_window_is_the_new_end_and_key_stability_is_marked() -> None:
    late = graph("late_clause")
    (art2,) = [e for e in supersedes(late) if "제2조" in e["src"]]
    assert (art2["valid_from"], art2["valid_to"]) == (20260901, 99991231)
    assert art2["props"]["key_stability"] == "stable"
    renum = supersedes(graph("renumbered"))
    assert renum
    assert {e["props"]["key_stability"] for e in renum} == {"positional"}
    # GR-03 (Q08): positional pairs carry props.sim; these short texts stay at the limit 0.3
    assert {e["props"]["sim"] for e in renum} == {0.3333}
    assert {e["confidence"] for e in renum} == {0.95}
    assert all("sim" not in e["props"] for e in supersedes(late))  # stable keys: no check


def test_shifted_numbers_get_no_rule_confidence_on_unrelated_pairs() -> None:
    """D-103: a pair version where every number moved -> the same-key pairs are unrelated
    texts, so none of them keeps 0.95 (08-graph.md 4.4)."""
    sups = supersedes(graph("shifted"))
    same_key = [e for e in sups if e["evidence"] == kid.EVIDENCE_SAME_CLAUSE_KEY]
    assert len(same_key) == 5
    assert {e["confidence"] for e in same_key} == {kid.POSITIONAL_LOW_CONFIDENCE}
    assert all(e["props"]["sim"] < 0.3 for e in same_key)
    # the new key 1.6 has no same-key pair and no Map B pair here -> no edge
    assert not [e for e in sups if "/1.6@" in e["src"]]


def test_threshold_decides_the_lowering() -> None:
    plan = plan_for("renumbered")
    low = supersedes(A.build_graph(plan, "ingest-2026-12-10", STABILITY, sim_min=0.34))
    assert {e["confidence"] for e in low} == {kid.POSITIONAL_LOW_CONFIDENCE}
    high = supersedes(A.build_graph(plan, "ingest-2026-12-10", STABILITY, sim_min=0.3333))
    assert {e["confidence"] for e in high} == {kid.RULE_CONFIDENCE}


def test_map_b_pairs_link_new_keys_only() -> None:
    plan = plan_for("shifted")
    key = "MFDS/KGT-SHIFT/"
    links = [
        A.PairLink(key + "1.6", "2026-05-01", key + "1.5", "2024-05-01", "similarity"),
        A.PairLink(key + "1.2", "2026-05-01", key + "1.1", "2024-05-01", "similarity"),
        A.PairLink(key + "1.6", "2025-01-01", key + "1.5", "2024-05-01", "similarity"),
        A.PairLink(key + "9.9", "2026-05-01", key + "1.1", "2024-05-01", "similarity"),
    ]
    rows = A.build_graph(plan, "ingest-2026-12-10", STABILITY, links, pair_conf=0.75)
    sups = supersedes(rows)
    (pair,) = [e for e in sups if e["evidence"] == kid.EVIDENCE_SIMILARITY]
    assert pair["src"] == "Clause:" + key + "1.6@2026-05-01"
    assert pair["dst"] == "Clause:" + key + "1.5@2024-05-01"
    assert (pair["how"], pair["source"], pair["confidence"]) == ("rule", "clauses", 0.75)
    assert pair["props"]["sim"] == 1.0
    assert pair["props"]["same_text"] is True
    assert pair["props"]["skipped"] == 0
    # 1.2 already has its same-key rule pair: the Map B pair is dropped (one edge per node)
    assert len([e for e in sups if e["src"].endswith("/1.2@2026-05-01")]) == 1
    assert A.minimum_check(rows) == []
    assert invariants.chain_problems(plan, rows.edges) == []


def test_llm_pair_and_stale_old_clause() -> None:
    plan = plan_for("shifted")
    key = "MFDS/KGT-SHIFT/"
    llm = [A.PairLink(key + "1.6", "2026-05-01", key + "1.5", "2024-05-01", "llm")]
    (pair,) = [
        e
        for e in supersedes(A.build_graph(plan, "r", STABILITY, llm))
        if e["evidence"] == kid.EVIDENCE_CHANGE_LLM
    ]
    assert (pair["how"], pair["source"]) == ("llm", "llm")
    assert pair["id"] == kid.edge_id("SUPERSEDES", pair["src"], pair["dst"], "llm")
    stale = [A.PairLink(key + "1.6", "2026-05-01", key + "7.7", "2024-05-01", "llm")]
    other = [A.PairLink(key + "1.6", "2026-05-01", key + "1.5", "2024-05-01", "number")]
    for links in (stale, other):
        rows = A.build_graph(plan, "r", STABILITY, links)
        assert not [e for e in supersedes(rows) if "/1.6@" in e["src"]]


def test_repealed_document_keeps_final_and_closes_at_the_repeal_date() -> None:
    rows = graph("repealed")
    reg = next(n for n in rows.nodes if n["label"] == kid.REGULATION)
    assert reg["props"]["lifecycle"] == "withdrawn"
    assert reg["props"]["ended_at"] == "2026-05-01"
    assert reg["valid_to"] == 20260501
    assert reg["doc_status"] == "final"
    latest = next(
        n for n in rows.nodes if n["id"].endswith("@2025-01-01") and n["label"] == "Clause"
    )
    assert (latest["doc_status"], latest["valid_to"]) == ("final", 20260501)
    active = next(n for n in graph("insert_middle").nodes if n["label"] == kid.REGULATION)
    assert active["props"]["lifecycle"] == "active"
    assert "ended_at" not in active["props"]


def test_draft_versions_have_nodes_but_no_supersedes() -> None:
    rows = graph("draft")
    draft = next(n for n in rows.nodes if n["id"] == "RegulationVersion:KGT-DRAFT@2026-08-01")
    assert (draft["doc_status"], draft["props"]["window_state"]) == ("draft", "draft")
    assert supersedes(rows) == []


def test_collection_version_uses_the_sentinel() -> None:
    rows = graph("collection_basis")
    rv = next(n for n in rows.nodes if n["id"] == "RegulationVersion:KGT-COLLECT@2026-12-07")
    assert rv["valid_from"] == 10000101
    assert rv["props"]["window_state"] == "open_no_start"
    assert "valid_from_basis" not in rv["props"]


def test_clause_title_parts() -> None:
    assert A.clause_title("제38조(생산 관리의무)", "제38조") == "생산 관리의무"
    assert A.clause_title("§211.100 Written procedures; deviations.", "211.100") == (
        "Written procedures; deviations."
    )
    assert A.clause_title("5.21", "5.21") is None
    assert A.clause_title("Chapter 5 Production", None) == "5 Production"
    assert A.clause_title(None, None) is None


def test_key_stability_rule() -> None:
    assert A.key_stability("law_kr", "MFDS/D/제1조", STABILITY) == "stable"
    assert A.key_stability("law_kr", "MFDS/D/h.2", STABILITY) == "positional"
    assert A.key_stability("baseline", "MFDS/D/제1조", STABILITY) == "positional"


def test_minimum_check_catches_each_problem() -> None:
    rows = graph("insert_middle")
    bad = A.GraphRows(nodes=[dict(n) for n in rows.nodes], edges=[dict(e) for e in rows.edges])
    bad.edges.append(dict(bad.edges[0]))  # duplicate id
    bad.edges[1] = {**bad.edges[1], "dst": "Clause:MFDS/KGT-INSERT/제9조@2026-01-01"}
    bad.edges[2] = {**bad.edges[2], "evidence": ""}
    bad.nodes[0] = {**bad.nodes[0], "doc_status": "withdrawn"}
    bad.edges[3] = {**bad.edges[3], "source": "guess"}
    problems = A.minimum_check(bad)
    assert any(p.startswith("duplicate id") for p in problems)
    assert any(p.startswith("dangling edge") for p in problems)
    assert any(p.startswith("empty evidence") for p in problems)
    assert any(p.startswith("doc_status outside") for p in problems)
    assert any(p.startswith("how/source outside") for p in problems)


def test_chunks_respect_rows_and_bytes() -> None:
    rows = [{"id": str(i), "props": {"x": "y" * 50}} for i in range(5)]
    assert [len(c) for c in A.chunks(rows, 2, 10**6)] == [2, 2, 1]
    assert [len(c) for c in A.chunks(rows, 100, 150)] == [1, 1, 1, 1, 1]
    assert A.chunks([], 2, 10) == []

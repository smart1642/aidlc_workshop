"""glue/references.py: REFERENCES from clause text (08-graph.md 3 · 4.5, KG-10, D-080 · D-152)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from glue import abox_load as A
from glue import references as R
from glue.model import Plan, plan_document
from kg import gate, tbox
from kg import ids as kid
from tests.unit.glue.temporal import STABILITY, doc_facts, load, version_doc

pytestmark = pytest.mark.py39
RUN = "ingest-2026-12-06"
T = tbox.load()
CTX = R.CiteContext.from_tbox(T, {"LAW-PHARM-ACT": "LAW"})
LAW_KEY = "LAW/LAW-PHARM-ACT/제31조의2"
SELF = "MFDS/KGT-INSERT/"


def _plan(texts: dict[tuple[str, int], str], runs: tuple[str, ...] = ("v1", "v2", "v3")) -> Plan:
    fx: dict[str, Any] = copy.deepcopy(load("insert_middle"))
    for (ver, i), text in texts.items():
        fx["versions"][ver]["clauses"][i]["text"] = text
    return plan_document(doc_facts(fx), [version_doc(fx, n) for n in runs])


CITING = "제1조에 따른 기준과 「약사법」 제31조의2 및 「없는법」 제5조를 따르고 제2조도 본다."


def test_same_doc_cross_doc_and_unresolved_citations() -> None:
    plan = _plan({("v3", 1): CITING, ("v1", 1): "제1조의 기준"})
    assert R.cited_keys(plan, CTX) == [LAW_KEY]
    targets = {LAW_KEY: [R.Target(LAW_KEY, "2020-01-01", 20200101, 99991231)]}
    rows = R.build(plan, CTX, targets, RUN)
    by_cited = {e["props"]["cited_text"]: e for e in rows.edges}
    # v3 cites 제1조 of its own version (valid on the citing clause's start)
    assert by_cited["제1조"]["dst"] in {
        "Clause:" + SELF + "제1조@2026-01-01",
        "Clause:" + SELF + "제1조@2024-01-01",
    }
    v3_own = [e for e in rows.edges if e["src"].endswith("제2조@2026-01-01")]
    assert [e["dst"] for e in v3_own if e["props"]["cited_text"] == "제1조"] == [
        "Clause:" + SELF + "제1조@2026-01-01"
    ]
    law = by_cited["「약사법」 제31조의2"]
    assert law["dst"] == "Clause:" + LAW_KEY + "@2020-01-01"
    assert law["props"]["dst_doc_id"] == "LAW-PHARM-ACT"
    assert law["confidence"] == 0.85
    assert law["evidence"] == "cite_patterns:kr_named_law_jo_mfds"
    assert rows.known == {law["dst"]: "Clause"}
    unknown = by_cited["「없는법」 제5조"]
    assert unknown["dst"].startswith("ExternalRef:")
    assert "dst_clause_key" not in unknown["props"]
    assert [n["props"]["first_cited_text"] for n in rows.nodes] == ["「없는법」 제5조"]
    # 제2조 citing 제2조 makes nothing
    assert all(e["props"].get("dst_clause_key") != SELF + "제2조" for e in v3_own)
    # v1 제2조 cites v1 제1조
    v1 = [e for e in rows.edges if e["src"].endswith("제2조@2024-01-01")]
    assert [e["dst"] for e in v1] == ["Clause:" + SELF + "제1조@2024-01-01"]


def test_rows_pass_the_tbox_gate() -> None:
    plan = _plan({("v3", 1): CITING})
    rows = R.build(plan, CTX, {}, RUN)
    base = A.build_graph(plan, RUN, STABILITY)
    assert gate.check(T, base.nodes + rows.nodes, base.edges + rows.edges, rows.known) == []


def test_unloaded_target_becomes_an_external_ref_with_the_key() -> None:
    rows = R.build(_plan({("v3", 1): "「약사법」 제31조의2"}), CTX, {}, RUN)
    assert len(rows.edges) == 1
    assert rows.nodes[0]["props"]["dst_clause_key"] == LAW_KEY
    assert rows.nodes[0]["id"] == kid.external_ref_id("「약사법」 제31조의2")
    assert rows.edges[0]["dst"] == rows.nodes[0]["id"]


def test_same_doc_external_ref_hash_carries_the_doc() -> None:
    # 제9조 is not in this document: an ExternalRef whose hash includes the citing doc
    rows = R.build(_plan({("v3", 1): "제9조를 본다"}), CTX, {}, RUN)
    assert rows.nodes[0]["id"] == kid.external_ref_id("제9조", "KGT-INSERT")
    assert rows.nodes[0]["props"]["dst_clause_key"] == SELF + "제9조"


def test_no_patterns_drafts_and_duplicates() -> None:
    fda = R.CiteContext(patterns={}, laws={}, doc_sources={})
    plan = _plan({("v3", 1): CITING})
    assert R.build(plan, fda, {}, RUN).edges == []
    twice = R.build(_plan({("v3", 1): "제1조와 제1조"}), CTX, {}, RUN)
    assert len(twice.edges) == 1


def test_pick_prefers_the_version_valid_on_the_start() -> None:
    a = R.Target("K/D/1", "2020-01-01", 20200101, 20230101)
    b = R.Target("K/D/1", "2023-01-01", 20230101, 99991231)
    assert R.pick([a, b], 20240101) == b
    assert R.pick([b, a], 20210101) == a
    assert R.pick([b], 20100101) == b  # nothing valid then: the earliest
    assert R.pick([], 20240101) is None

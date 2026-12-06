"""glue/graph_rules.py: Agency · ISSUED_BY · version SUPERSEDES · REPLACES · misfits (KG-08)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from glue import graph_rules as G
from glue.model import plan_document
from kg import ids as kid
from kg import tbox
from tests.unit.glue.temporal import NAMES, doc_facts, load, plan_for, version_doc

pytestmark = pytest.mark.py39
RUN = "ingest-2026-12-06"
AGENCIES = tbox.load().agency_vocab()


def test_issued_by_from_a_vocab_agency() -> None:
    rows = G.build(plan_for("insert_middle"), RUN, AGENCIES)
    assert [n["id"] for n in rows.nodes] == ["Agency:MFDS"]
    agency = rows.nodes[0]
    assert (agency["valid_from"], agency["valid_to"]) == (0, 99991231)
    assert agency["props"] == {"code": "MFDS", "name": "식품의약품안전처"}
    issued = [e for e in rows.edges if e["label"] == kid.ISSUED_BY]
    assert len(issued) == 1
    assert issued[0]["src"] == "Regulation:KGT-INSERT"
    assert issued[0]["evidence"] == kid.EVIDENCE_ISSUER
    assert rows.queue == []


def test_issuer_outside_the_vocab_goes_to_the_queue() -> None:
    fx = load("insert_middle")
    doc = replace(doc_facts(fx), source="LAW", issuer="")
    plan = plan_document(doc, [version_doc(fx, n) for n in fx["runs"][-1]])
    rows = G.build(plan, RUN, AGENCIES)
    assert rows.nodes == []  # no Agency:LAW (D-030)
    assert [e for e in rows.edges if e["label"] == kid.ISSUED_BY] == []
    assert rows.queue == [
        {
            "kind": "agency",
            "value": "LAW",
            "doc_id": "KGT-INSERT",
            "source": "LAW",
            "field": "issuer",
            "run_id": RUN,
        }
    ]


def test_version_supersedes_links_adjacent_final_versions() -> None:
    rows = G.build(plan_for("insert_middle"), RUN, AGENCIES)
    sup = [e for e in rows.edges if e["label"] == kid.SUPERSEDES]
    assert [(e["props"]["to_ver"], e["props"]["from_ver"]) for e in sup] == [
        ("2025-01-01", "2024-01-01"),
        ("2026-01-01", "2025-01-01"),
    ]
    assert {e["evidence"] for e in sup} == {kid.EVIDENCE_VERSION_ORDER}
    assert {e["props"]["conflict"] for e in sup} == {False}
    assert sup[0]["src"] == "RegulationVersion:KGT-INSERT@2025-01-01"
    # drafts take no part
    draft = G.build(plan_for("draft"), RUN, AGENCIES)
    assert [e for e in draft.edges if e["label"] == kid.SUPERSEDES] == []


def test_replaces_needs_a_stored_target() -> None:
    plan = plan_for("insert_middle")
    rows = G.build(
        plan, RUN, AGENCIES, ["OLD-A", "OLD-B", "KGT-INSERT"], {"OLD-A": (20100101, 20240101)}
    )
    rep = [e for e in rows.edges if e["label"] == kid.REPLACES]
    assert [(e["dst"], e["valid_from"], e["valid_to"]) for e in rep] == [
        ("Regulation:OLD-A", 20100101, 20240101)
    ]
    assert rep[0]["props"] == {"doc_id": "KGT-INSERT"}
    assert rows.skipped == [
        "REPLACES KGT-INSERT -> itself",
        "REPLACES KGT-INSERT -> OLD-B (not loaded)",
    ]


@pytest.mark.parametrize("name", NAMES)
def test_no_misfits_in_the_temporal_fixtures(name: str) -> None:
    plan = plan_for(name)
    rows = G.build(plan, RUN, AGENCIES)
    assert G.misfits(plan, rows.edges, replaced=False) == []


def test_misfit_when_a_closed_version_has_no_supersedes() -> None:
    plan = plan_for("insert_middle")
    assert G.misfits(plan, [], replaced=False) == [
        "closed version outside SUPERSEDES: RegulationVersion:KGT-INSERT@2024-01-01",
        "closed version outside SUPERSEDES: RegulationVersion:KGT-INSERT@2025-01-01",
    ]
    assert G.misfits(plan, [], replaced=True) == []  # a REPLACES target
    assert G.misfits(plan_for("repealed"), [], replaced=False) == []

"""kg/gate.py: the TBox validation gate and the structure warnings (08-graph.md 11.1 · 10.3)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from kg import gate, tbox
from kg import ids as kid

pytestmark = pytest.mark.py39

T = tbox.load()
DOC = "KGT-GATE"
KEY = "MFDS/" + DOC + "/제1조"
RV = kid.version_id_node(DOC, "2026-01-01")
CL = kid.clause_node_id(KEY + "@2026-01-01")
EXT = kid.external_ref_id("21 CFR 11", None)


def _rows() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    nodes = [
        {
            "id": RV,
            "label": "RegulationVersion",
            "props": {
                "doc_id": DOC,
                "version_id": "2026-01-01",
                "version_basis": "effective",
                "file_sha": "f" * 64,
                "parsed_prefix": "parsed/x/",
                "window_state": "open",
            },
            "valid_from": 20260101,
            "valid_to": 99991231,
            "doc_status": "final",
        },
        {
            "id": CL,
            "label": "Clause",
            "props": {
                "clause_key": KEY,
                "clause_ver_id": KEY + "@2026-01-01",
                "doc_id": DOC,
                "version_id": "2026-01-01",
                "section_path": [],
                "text_sha": "sha256:" + "a" * 64,
                "file_sha": "f" * 64,
                "is_deleted": False,
                "window_state": "open",
            },
            "valid_from": 20260101,
            "valid_to": 99991231,
            "doc_status": "final",
        },
        {
            "id": "Topic:deviation",
            "label": "Topic",
            "props": {"slug": "deviation", "pref_ko": "일탈", "pref_en": "Deviation"},
            "valid_from": 0,
            "valid_to": 99991231,
            "doc_status": "final",
        },
        {
            "id": EXT,
            "label": "ExternalRef",
            "props": {"citation": "21 cfr 11", "first_cited_text": "21 CFR 11"},
            "valid_from": 0,
            "valid_to": 99991231,
            "doc_status": "final",
        },
    ]
    edges = [
        {
            "id": kid.edge_id("HAS_CLAUSE", RV, CL, "clauses"),
            "label": "HAS_CLAUSE",
            "src": RV,
            "dst": CL,
            "props": {"doc_id": DOC, "order": 0},
            "how": "rule",
            "source": "clauses",
            "confidence": 0.95,
            "evidence": "clauses.json",
            "draft": False,
        },
        {
            "id": kid.edge_id("ABOUT", CL, "Topic:deviation", "llm"),
            "label": "ABOUT",
            "src": CL,
            "dst": "Topic:deviation",
            "props": {"doc_id": DOC},
            "how": "llm",
            "source": "llm",
            "confidence": 0.8,
            "evidence": "judgement:ingest-2026-12-06",
            "draft": False,
        },
        {
            "id": kid.edge_id("REFERENCES", CL, EXT, "cite_patterns"),
            "label": "REFERENCES",
            "src": CL,
            "dst": EXT,
            "props": {"doc_id": DOC, "cited_text": "21 CFR 11"},
            "how": "rule",
            "source": "cite_patterns",
            "confidence": 0.85,
            "evidence": "cite_patterns:fda_cfr_section",
            "draft": False,
        },
    ]
    return nodes, edges


def test_valid_rows_pass() -> None:
    nodes, edges = _rows()
    assert gate.check(T, nodes, edges) == []


@pytest.mark.parametrize(
    ("where", "path", "value", "message"),
    [
        ("node", (1, "label"), "Section", "unknown label"),
        ("node", (1, "props", "colour"), "red", "prop outside the TBox: colour"),
        ("node", (1, "props", "window_state"), "maybe", "prop window_state is not"),
        ("node", (1, "id"), "Clause:other@2026-01-01", "id is not the idRule"),
        ("node", (2, "valid_from"), 20260101, "a timeless label with a time"),
        ("node", (0, "doc_status"), "gone", "doc_status outside the enum"),
        ("node", (3, "id"), "ExternalRef:0000000000000000", "id is not the citation hash"),
        ("edge", (0, "confidence"), 0.5, "confidence outside"),
        ("edge", (0, "evidence"), "", "evidence missing"),
        ("edge", (0, "how"), "llm", "how/source outside"),
        ("edge", (0, "dst"), "Clause:nowhere@2026-01-01", "dangling edge"),
        ("edge", (0, "id"), "E:0", "id is not the kg/ids.py recipe"),
        ("edge", (1, "dst"), RV, "is not allowed"),
        ("edge", (1, "label"), "LIKES", "unknown edge"),
        ("edge", (1, "draft"), "no", "draft is not a boolean"),
    ],
)
def test_each_violation_is_found(
    where: str, path: tuple[Any, ...], value: Any, message: str
) -> None:
    nodes, edges = _rows()
    rows = nodes if where == "node" else edges
    target: Any = rows[path[0]]
    for key in path[1:-1]:
        target = target[key]
    target[path[-1]] = value
    found = gate.check(T, nodes, edges)
    assert any(message in p for p in found), found


def test_duplicates_known_ends_and_the_cap() -> None:
    nodes, edges = _rows()
    assert gate.check(T, [*nodes, nodes[0]], edges) == ["duplicate id " + RV]
    # an end stored by an earlier document is not dangling when the caller knows it
    other = "Clause:MFDS/OTHER/제2조@2025-01-01"
    ref = copy.deepcopy(edges[2])
    ref.update(dst=other, id=kid.edge_id("REFERENCES", CL, other, "cite_patterns"))
    ref["props"]["dst_clause_key"] = "MFDS/OTHER/제2조"
    assert any("dangling" in p for p in gate.check(T, nodes, [ref]))
    assert gate.check(T, nodes, [ref], known={other: "Clause"}) == []
    many = [dict(edges[0], confidence=0.1) for _ in range(gate.MAX_PER_KIND + 3)]
    capped = gate.check(T, nodes, many)
    assert capped[-1] == "3 more violations"


def test_structure_warnings() -> None:
    nodes, edges = _rows()
    found = gate.warnings(T, nodes, [*edges, dict(edges[1], id="E:x")])
    assert "2 edges ABOUT " + CL + " -> Topic:deviation" in found
    assert "ExternalRef share of REFERENCES 1/1" in found
    assert "clauses without a topic 0/1" in found
    assert gate.warnings(T, nodes, edges[:1]) == []
    crowded = [dict(edges[1], src="Clause:" + str(i)) for i in range(201)]
    assert "Topic:deviation has 201 clauses (over 200)" in gate.warnings(T, nodes, crowded)

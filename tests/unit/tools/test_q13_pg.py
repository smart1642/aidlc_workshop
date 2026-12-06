"""The SQL of the Q13 tools on PostgreSQL (marker pg), read as rqa_readonly: get_revision_history ·
compare_versions · list_sources (tools/search/versions.py) and find_anchor · graph_neighbors ·
traverse (tools/graph/explore.py). Rows are invented, written as rqa_etl."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from typing import Any

import pytest

from tests.unit.glue.conftest import db as db
from tests.unit.tools.rows import DOC, KEY, TEXT_V1, clause_row
from tests.unit.tools.test_tools_pg import _clause
from tools.common import ToolDeps
from tools.graph import explore as X
from tools.search import versions as V

pytestmark = pytest.mark.pg
TODAY = date(2026, 12, 6)
REG = "Regulation:" + DOC
V19, V21, V24 = (DOC + "@" + v for v in ("2019-01-01", "2021-03-01", "2024-08-01"))
C21, C24 = "Clause:" + KEY + "@2021-03-01", "Clause:" + KEY + "@2024-08-01"
PRESENCE: dict[str, Any] = {
    "schema_version": "1.0",
    "generated_at": "2026-12-04T09:00:00Z",
    "run_id": "ingest-2026-12-04",
    "nodes": {"Regulation": 2, "RegulationVersion": 3, "Clause": 2, "Agency": 1},
    "edges": {"HAS_VERSION": 3, "HAS_CLAUSE": 2, "SUPERSEDES": 1, "ISSUED_BY": 1},
    "degree_max": {"HAS_CLAUSE": {"out": 1, "in": 1}, "HAS_VERSION": {"out": 3, "in": 1}},
}


def _node(db: Any, nid: str, label: str, props: dict[str, Any], **kw: Any) -> None:
    db.execute(
        "INSERT INTO kg.node (id, label, props, valid_from, valid_to, doc_status, in_source,"
        " run_id) VALUES (:id, :label, :props, :vf, :vt, :st, :ins, 'run-test')",
        {
            "id": nid,
            "label": label,
            "props": props,
            "vf": kw.get("vf", 0),
            "vt": kw.get("vt", 99991231),
            "st": kw.get("st", "final"),
            "ins": kw.get("ins", True),
        },
    )


def _edge(db: Any, label: str, src: str, dst: str, draft: bool = False) -> None:
    db.execute(
        "INSERT INTO kg.edge (id, label, src, dst, how, confidence, draft, run_id)"
        " VALUES (:id, :label, :src, :dst, 'rule', 0.95, :draft, 'run-test')",
        {"id": label + ":" + src + ">" + dst, "label": label, "src": src, "dst": dst,
         "draft": draft},
    )  # fmt: skip


def _version(db: Any, vid: str, vf: int, vt: int, **kw: Any) -> None:
    version_id = vid.split("@", 1)[1]
    props = {
        "doc_id": DOC,
        "version_id": version_id,
        "version_label": version_id + " 개정",
        "version_basis": "effective",
        "window_state": "open" if vt == 99991231 else "closed",
    }
    _node(db, "RegulationVersion:" + vid, "RegulationVersion", props, vf=vf, vt=vt, **kw)
    _edge(db, "HAS_VERSION", REG, "RegulationVersion:" + vid)


def _change(db: Any, from_ver: str, to_ver: str, change_type: str, cls: str | None) -> None:
    db.execute(
        "INSERT INTO meta.clause_change (clause_key, from_key, from_ver, to_ver, change_type,"
        " match_method, match_score, change_class, summary, run_id, doc_id)"
        " VALUES (:k, :fk, :f, :t, :ct, 'key', 0.9, :cls, '요약', 'run-test', :doc)",
        {"k": KEY, "fk": KEY if from_ver else None, "f": from_ver, "t": to_ver,
         "ct": change_type, "cls": cls, "doc": DOC},
    )  # fmt: skip


@pytest.fixture
def q13_db(db: Any) -> Iterator[Any]:
    _clause(db, clause_row("2021-03-01", valid_from=20210301, valid_to=20240801,
                           window_state="closed", text=TEXT_V1))  # fmt: skip
    _clause(db, clause_row("2024-08-01"))
    _node(db, REG, "Regulation", {"doc_id": DOC, "source": "MFDS", "title": "GMP 규정"})
    _node(db, "Regulation:OLD-DOC", "Regulation",
          {"doc_id": "OLD-DOC", "source": "MFDS", "title": "옛 규정", "lifecycle": "withdrawn",
           "replaced_by": DOC})  # fmt: skip
    _node(db, "Regulation:GONE", "Regulation", {"doc_id": "GONE", "source": "FDA"}, ins=False)
    _node(db, "Agency:MFDS", "Agency", {"code": "MFDS", "name": "식품의약품안전처"},
          vf=None, vt=None, st=None)  # fmt: skip
    _edge(db, "ISSUED_BY", REG, "Agency:MFDS")
    _version(db, V19, 20190101, 20210301)
    _version(db, V21, 20210301, 20240801)
    _version(db, V24, 20240801, 99991231)
    _version(db, DOC + "@2026-01-01", 20260101, 99991231, st="draft")  # never shown
    _edge(db, "HAS_CLAUSE", "RegulationVersion:" + V21, C21)
    _edge(db, "HAS_CLAUSE", "RegulationVersion:" + V24, C24)
    _edge(db, "SUPERSEDES", C24, C21)
    _change(db, "2019-01-01", "2021-03-01", "modified", "editorial")
    _change(db, "2021-03-01", "2024-08-01", "modified", None)  # unclassified -> substantive
    db.execute("RESET ROLE")
    db.execute("SET ROLE rqa_readonly")
    yield db
    db.execute("RESET ROLE")
    db.execute("SET ROLE rqa_etl")


def _deps(db: Any) -> ToolDeps:
    return ToolDeps(sql=db, today=lambda: TODAY, presence=lambda: PRESENCE)


def test_revision_history_final_versions_with_counts(q13_db: Any) -> None:
    out = V.get_revision_history(_deps(q13_db), {"doc_id": DOC})
    got = [(v["version_id"], v["substantive"], v["editorial"]) for v in out["versions"]]
    assert got == [("2019-01-01", 0, 0), ("2021-03-01", 0, 1), ("2024-08-01", 1, 0)]
    assert out["versions"][-1]["valid_to"] == "9999-12-31"
    window = V.get_revision_history(_deps(q13_db), {"doc_id": DOC, "from": "2022-01-01"})
    assert [v["version_id"] for v in window["versions"]] == ["2021-03-01", "2024-08-01"]
    none = V.get_revision_history(_deps(q13_db), {"doc_id": "NO-DOC"})
    assert none["not_confirmed"] is True


def test_compare_versions_reads_texts_and_window(q13_db: Any) -> None:
    by_key = V.compare_versions(
        _deps(q13_db), {"clause_key": KEY, "from_ver": "2021-03-01", "to_ver": "2024-08-01"}
    )
    (change,) = by_key["changes"]
    assert change["to_ver"] == "2024-08-01"
    assert change["diff"] is not None
    assert "{+지체 없이+}" in change["diff"]
    by_doc = V.compare_versions(
        _deps(q13_db), {"doc_id": DOC, "from_ver": "2019-01-01", "to_ver": "2024-08-01"}
    )
    assert [c["to_ver"] for c in by_doc["changes"]] == ["2021-03-01", "2024-08-01"]
    assert by_doc["changes"][0]["diff"] is None  # no 2019 clause text in meta.clause
    empty = V.compare_versions(
        _deps(q13_db), {"doc_id": DOC, "from_ver": "2024-08-01", "to_ver": "2025-01-01"}
    )
    assert empty["not_confirmed"] is True


def test_list_sources_newest_final_version(q13_db: Any) -> None:
    out = V.list_sources(_deps(q13_db), {})
    by = {s["doc_id"]: s for s in out["sources"]}
    assert set(by) == {DOC, "OLD-DOC"}  # GONE is not in_source
    assert by[DOC]["latest_version_id"] == "2024-08-01"  # the draft 2026 version is skipped
    assert by["OLD-DOC"]["status"] == "withdrawn"
    assert by["OLD-DOC"]["latest_version_id"] is None
    assert V.list_sources(_deps(q13_db), {"agency": "fda"})["not_confirmed"] is True


def test_find_anchor_by_vocab_and_props(q13_db: Any) -> None:
    vocab = X.find_anchor(_deps(q13_db), {"text": "식약처"})
    assert [c["node_id"] for c in vocab["candidates"]] == ["Agency:MFDS"]
    old = X.find_anchor(_deps(q13_db), {"text": "OLD-DOC"})
    assert [(c["node_id"], c["match"]) for c in old["candidates"]] == [
        ("Regulation:OLD-DOC", "props")
    ]
    both = X.find_anchor(_deps(q13_db), {"text": DOC})  # "MFDS" in the doc_id hits the vocab
    found = {c["node_id"]: c for c in both["candidates"]}
    assert {REG, "Agency:MFDS", "RegulationVersion:" + V24} <= set(found)
    # anchor mode: every in_source node, with doc_status so the caller can tell a draft
    assert found["RegulationVersion:" + DOC + "@2026-01-01"]["doc_status"] == "draft"
    gone = X.find_anchor(_deps(q13_db), {"text": "GONE"})  # not in_source
    assert gone["not_confirmed"] is True


def test_graph_neighbors_follow_as_of(q13_db: Any) -> None:
    out = X.graph_neighbors(_deps(q13_db), {"node_id": C24, "direction": "both"})
    labels = {(e["label"], e["src"], e["dst"]) for e in out["edges"]}
    assert ("SUPERSEDES", C24, C21) in labels
    assert ("HAS_CLAUSE", "RegulationVersion:" + V24, C24) in labels
    old = X.graph_neighbors(
        _deps(q13_db), {"node_id": REG, "rel_types": ["HAS_VERSION"], "as_of": "2020-06-01"}
    )
    assert [n["id"] for n in old["nodes"]] == ["RegulationVersion:" + V19]


def test_traverse_version_to_clause_follows_as_of(q13_db: Any) -> None:
    args = {"from_label": "RegulationVersion", "to_label": "Clause",
            "anchor_id": "RegulationVersion:" + V21}  # fmt: skip
    out = X.traverse(_deps(q13_db), {**args, "as_of": "2022-01-01"})
    assert out["routes"][0] == ["HAS_CLAUSE:out:Clause"]
    assert [p["nodes"][-1]["id"] for p in out["paths"]] == [C21]
    later = X.traverse(_deps(q13_db), {**args, "as_of": "2025-01-01"})  # C21 closed in 2024
    assert later["paths"] == []
    assert later["not_confirmed"] is True
    none = X.traverse(
        _deps(q13_db), {"from_label": "Regulation", "to_label": "Clause", "anchor_id": REG}
    )
    assert none["routes"] == []  # RegulationVersion is no transit label (D-103)

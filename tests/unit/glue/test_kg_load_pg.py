"""Q10 load SQL on PostgreSQL (marker pg): rule edges and the full presence, the stored-row
lookups, the kg.judgement upsert of kg-propose, ABOUT from verdicts, a person's rejection kept
across runs (D-078) and the export. Statements run as rqa_etl (grants of 0009)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from glue import kg_load as KL
from glue import load as L
from kg import about as AB
from kg import tbox
from rqa_common import s3keys
from rqa_common.adapters.fake import FakeLLM
from tests.unit.glue.conftest import db as db
from tests.unit.glue.test_load import MANIFEST, RUN, World

pytestmark = pytest.mark.pg
CTX = KL.KgContext.build(tbox.load(), [{"doc_id": "KGT-INSERT", "source": "MFDS"}])
KEY1 = "MFDS/KGT-INSERT/제1조"


def world() -> World:
    w = World()
    for ver in ("v1", "v2", "v3"):
        w.version("insert_middle", ver)
    w.seal()
    return w


def run_on(db: Any, w: World, run_id: str = RUN, **kw: Any) -> dict[str, Any]:
    deps = w.deps()
    deps.sql = db
    deps.kg = CTX
    for k, v in kw.pop("deps", {}).items():
        setattr(deps, k, v)
    if run_id != RUN:
        key = s3keys.staging_prefix("parse", RUN) + "results.json"
        w.store.put(s3keys.staging_prefix("parse", run_id) + "results.json", w.store.get(key))
    return L.run(L.Args(run_id=run_id, manifest_key=MANIFEST, **kw), deps)


def _rows(db: Any, sql: str) -> list[dict[str, Any]]:
    return [dict(r) for r in db.query(sql)]


def test_rule_edges_presence_lookups_and_export(db: Any) -> None:
    w = world()
    first = run_on(db, w, export=True)
    assert first["failed_docs"] == []
    labels = _rows(
        db,
        "SELECT label, count(*) AS n FROM kg.edge WHERE in_source"
        " AND label IN ('ISSUED_BY', 'SUPERSEDES') GROUP BY label ORDER BY label",
    )
    assert {r["label"]: r["n"] for r in labels}["ISSUED_BY"] == 1
    presence = json.loads(w.store.get(s3keys.PRESENCE_KEY))
    tbox.check_presence(presence)
    assert presence["nodes"]["Agency"] == 1
    assert presence["edges_by_source"]["ISSUED_BY"] == {"MFDS": 1}
    assert presence["degree_max"]["ISSUED_BY"] == {"out": 1, "in": 1}
    assert "window_state" in presence["props"]["Clause"]
    second = run_on(db, w, "ingest-2026-12-11")
    for key in ("n_clauses_upserted", "n_closed_nodes", "n_closed_edges"):
        assert second[key] == 0, key
    assert KL.stored_windows(db, ["KGT-INSERT", "NONE"]) == {"KGT-INSERT": (20240101, 99991231)}
    targets = KL.stored_targets(db, [KEY1])
    assert [t.version_id for t in targets[KEY1]] == ["2024-01-01", "2025-01-01", "2026-01-01"]
    nodes = w.store.get(s3keys.kg_export_prefix(RUN) + "nodes.jsonl").decode("utf-8")
    assert '"Agency:MFDS"' in nodes


def test_propose_then_about_edges_and_a_kept_rejection(db: Any) -> None:
    w = world()
    llm = FakeLLM()
    pick = {"id": "quality_system", "quote": "관리 기준"}
    llm.script("kg_propose", {"clause_ver_id": "x", "topics": [pick]})
    llm.script("default", {"clause_ver_id": "x", "topics": []})
    llm.script("kg_verify", {"verdicts": [{"id": "quality_system", "verdict": "UNSURE"}]})
    out = run_on(
        db,
        w,
        stage="propose",
        doc_ids=("KGT-INSERT",),
        deps={"llm": llm, "propose_model": lambda node: "fake-model"},
    )
    assert out["verdicts"]["UNSURE"] == 1
    stored = _rows(db, "SELECT subject, object, verdict, prompt_version FROM kg.judgement")
    assert [(r["object"], r["verdict"]) for r in stored] == [("Topic:quality_system", "UNSURE")]
    assert stored[0]["prompt_version"] == AB.prompt_version()
    s = run_on(db, w)
    assert s["failed_docs"] == []
    about_sql = (
        "SELECT id, draft, l3_status, in_source, confidence FROM kg.edge"
        " WHERE label = 'ABOUT' ORDER BY id"
    )
    about = _rows(db, about_sql)
    assert about
    assert {(r["draft"], r["l3_status"]) for r in about} == {(True, None)}
    reviews = _rows(db, "SELECT kind FROM review.item WHERE kind = 'about_rejected'")
    assert len(reviews) == len(about)
    # the verdict becomes CORRECT (re-judged): the draft flag moves on the next load ...
    db.execute("UPDATE kg.judgement SET verdict = 'CORRECT'")
    # ... except on an edge a person already answered (D-078)
    db.execute(
        "UPDATE kg.edge SET l3_status = 'human_rejected', in_source = false WHERE id = :id",
        {"id": about[0]["id"]},
    )
    run_on(db, w, "ingest-2026-12-11")
    after = {r["id"]: r for r in _rows(db, about_sql)}
    kept = after[about[0]["id"]]
    assert (kept["l3_status"], kept["in_source"], kept["draft"]) == ("human_rejected", False, True)
    for eid, r in after.items():
        if eid != about[0]["id"]:
            assert (r["draft"], r["l3_status"]) == (False, "auto_verified")
            assert abs(r["confidence"] - 0.8) < 1e-6

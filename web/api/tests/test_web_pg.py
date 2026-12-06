"""Q15 · Q19 SQL of the web API on PostgreSQL as `rqa_app` (11-web.md 14 "2차", D-169 · D-172):
documents, `?key=&as_of=`, diff, review list and decision (INSERT only), eval runs, pattern
decisions (INSERT only, migration 0170). Marker `pg`."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest
from web_helpers import GsiRegistry

from rqa_common.errors import NotFoundError
from rqa_web.paging import Page
from rqa_web.services import date_rules as DR
from rqa_web.services import documents as D
from rqa_web.services import eval_repo as E
from rqa_web.services import reviews as R
from tests.unit.conftest import pg as pg
from tests.unit.glue.conftest import db as db

pytestmark = pytest.mark.pg

KEY = "MFDS/MFDS-GMP-REG/제12조"
OLD_KEY = "MFDS/MFDS-GMP-REG/제11조"
RUN_A = "eval-qa-20261205T010000Z-abc1234"
RUN_B = "eval-qa-20261206T010000Z-def5678"
CLAUSE_SQL = """INSERT INTO meta.clause (clause_ver_id, clause_key, doc_id, version_id, text,
  text_sha, valid_from, valid_to, doc_status, file_sha, parsed_prefix, source, version_label,
  version_basis, window_state, run_id)
VALUES (:cvid, :key, 'MFDS-GMP-REG', :ver, :text, :sha, :vf, :vt, :st, :fsha, 'parsed/x/',
  'MFDS', :label, 'effective', 'closed', 'ingest-2024-08-02')"""


def _clause(db: Any, key: str, ver: str, text: str, vf: int, vt: int, st: str = "final") -> None:
    db.execute(
        CLAUSE_SQL,
        {"cvid": key + "@" + ver, "key": key, "ver": ver, "text": text, "sha": "sha256:" + "0" * 64,
         "vf": vf, "vt": vt, "st": st, "fsha": "f" * 64, "label": ver + " 개정"},
    )  # fmt: skip


@pytest.fixture
def app_db(db: Any) -> Iterator[Any]:
    """Rows written as rqa_etl / rqa_logwriter, then the web account rqa_app."""
    _clause(db, OLD_KEY, "2021-03-01", "기록을 3년 보관한다.", 20210301, 20240801)
    _clause(db, KEY, "2024-08-01", "기록을 5년 보관한다.", 20240801, 99991231)
    _clause(db, KEY, "2026-01-01", "초안", 20260101, 99991231, st="draft")
    db.execute(
        "INSERT INTO meta.clause_change (clause_key, from_key, from_ver, to_ver, change_type,"
        " match_method, match_score, change_class, summary, run_id, doc_id) VALUES (:k, :fk,"
        " '2021-03-01', '2024-08-01', 'renumbered', 'similarity', 0.9, 'substantive', '기간',"
        " 'ingest-2024-08-02', 'MFDS-GMP-REG')",
        {"k": KEY, "fk": OLD_KEY},
    )
    for i, kind in enumerate(("same_label_changed", "tbox_violation", "future_kind")):
        db.execute(
            "INSERT INTO review.item (id, kind, doc_id, reason, run_id, payload, created_at)"
            " VALUES (:id, :kind, 'MFDS-GMP-REG', 'r', 'collect-2026-12-06', CAST(:p AS jsonb),"
            " now() - make_interval(mins => :age))",
            {"id": "rv-" + str(i), "kind": kind, "p": json.dumps({"n": i}), "age": i},
        )
    db.execute("RESET ROLE")
    db.execute("SET ROLE rqa_logwriter")
    for run, ts in ((RUN_A, "2026-12-05T01:00:00Z"), (RUN_B, "2026-12-06T01:00:00Z")):
        db.execute(
            "INSERT INTO app.eval_run (run_id, ts, kind, summary) VALUES (:r, CAST(:ts AS"
            " timestamptz), 'qa', CAST(:s AS jsonb))",
            {"r": run, "ts": ts, "s": json.dumps({"gate_keys": {"gold_cited_rate": 0.7}})},
        )
        for q, passed in (("G01", run == RUN_B), ("G02", True)):
            db.execute(
                "INSERT INTO app.eval_item (run_id, q_id, q_type, scores, actual, passed) VALUES"
                " (:r, :q, 'single', CAST(:s AS jsonb), CAST(:a AS jsonb), :p)",
                {"r": run, "q": q, "s": json.dumps({"r5": int(passed)}),
                 "a": json.dumps({"trace": {"n": 1}}), "p": passed},
            )  # fmt: skip
    db.execute("RESET ROLE")
    db.execute("SET ROLE rqa_app")
    yield db
    db.execute("RESET ROLE")
    db.execute("SET ROLE rqa_etl")


def test_documents_key_as_of_and_diff(app_db: Any) -> None:
    out = D.documents(app_db, "MFDS", Page.of(10, None))
    (doc,) = out["items"]
    assert [v["version_id"] for v in doc["versions"]] == ["2026-01-01", "2024-08-01", "2021-03-01"]
    assert D.documents(app_db, "FDA", Page.of(10, None))["items"] == []
    now = D.clause_at(app_db, KEY, "2025-01-01")
    assert now["clause"]["text"] == "기록을 5년 보관한다."
    assert [v["version_id"] for v in now["versions"]] == ["2024-08-01"]  # drafts are not chips
    diff = D.clause_diff(app_db, KEY, "2021-03-01", "2024-08-01")
    assert diff["from_key"] == OLD_KEY
    assert diff["change"]["change_type"] == "renumbered"
    assert {"op": "del", "text": "3년"} in diff["diff"]
    with pytest.raises(NotFoundError):
        D.clause_diff(app_db, KEY, "2019-01-01", "2019-06-01")


def test_reviews_list_and_insert_only_decision(app_db: Any) -> None:
    page = R.list_items(app_db, None, "open", Page.of(2, None))
    assert [i["id"] for i in page["items"]] == ["rv-0", "rv-1"]
    assert page["items"][0]["payload"] == {"n": 0}
    assert page["next_cursor"]
    body = R.DecisionBody(decision="reject", memo="틀림")
    assert R.decide(app_db, "rv-1", body, "rev-1")["closes"] is True
    R.decide(app_db, "rv-0", R.DecisionBody(decision="memo", memo="볼 것"), "rev-1")
    still_open = R.list_items(app_db, None, "open", Page.of(10, None))["items"]
    assert [i["id"] for i in still_open] == ["rv-0", "rv-2"]
    closed = R.list_items(app_db, "tbox_violation", "closed", Page.of(10, None))["items"]
    assert closed[0]["decision"]["memo"] == "틀림"
    assert closed[0]["n_decisions"] == 1
    with pytest.raises(Exception, match="permission denied"):
        app_db.execute("UPDATE review.item SET reason = 'x'")
    with pytest.raises(Exception, match="permission denied"):
        app_db.execute("DELETE FROM review.decision")
    with pytest.raises(NotFoundError):
        R.decide(app_db, "rv-none", body, "rev-1")


def test_eval_runs_detail_and_compare(app_db: Any) -> None:
    runs = E.runs(app_db, "qa", Page.of(10, None))["items"]
    assert [r["run_id"] for r in runs] == [RUN_B, RUN_A]
    assert runs[0]["gate_keys"] == {"gold_cited_rate": 0.7}
    detail = E.run_detail(app_db, RUN_A, True, Page.of(10, None))
    assert [i["q_id"] for i in detail["items"]] == ["G01"]
    assert detail["items"][0]["trace"] == {"n": 1}
    cmp = E.compare(app_db, RUN_A, RUN_B)
    assert cmp["counts"]["fixed"] == 1
    assert cmp["counts"]["same"] == 1


def test_pattern_decision_is_insert_only(app_db: Any) -> None:
    text = DR.load_sources_text()
    rules = DR.parse_sources(text)["sources"]
    mfds = next(s for s in rules if s["source"] == "MFDS")["date_rules"]
    body = DR.PatternDecisionBody(rule_hash=DR.rule_hash(mfds), decision="approve", memo="ok")
    out = DR.decide_rules(app_db, GsiRegistry(), "MFDS", body, "rev-1", "abc1234", text)
    assert out["patch"].startswith("rqa pattern approval: MFDS")
    memo = DR.PatternDecisionBody(rule_hash=DR.rule_hash(mfds), decision="memo")
    DR.decide_rules(app_db, GsiRegistry(), "MFDS", memo, "rev-2", "abc1234", text)
    rows = app_db.query(
        "SELECT site_code, rule_hash, decision, memo, user_sub FROM app.pattern_decision"
        " ORDER BY ts"
    )
    assert rows == [
        {"site_code": "MFDS", "rule_hash": DR.rule_hash(mfds), "decision": "approve",
         "memo": "ok", "user_sub": "rev-1"},
        {"site_code": "MFDS", "rule_hash": DR.rule_hash(mfds), "decision": "memo",
         "memo": None, "user_sub": "rev-2"},
    ]  # fmt: skip
    with pytest.raises(Exception, match="permission denied"):
        app_db.execute("UPDATE app.pattern_decision SET memo = 'x'")
    with pytest.raises(Exception, match="permission denied"):
        app_db.execute("DELETE FROM app.pattern_decision")
    with pytest.raises(Exception, match="check"):
        app_db.execute(
            "INSERT INTO app.pattern_decision (site_code, rule_hash, decision, user_sub)"
            " VALUES ('MFDS', 'NOT-A-HASH', 'approve', 'rev-1')"
        )

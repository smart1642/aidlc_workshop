"""`review.item` INSERT on PostgreSQL as `rqa_logwriter` (09 9.1, migration 0060, D-053)."""

from __future__ import annotations

from typing import Any

import pytest

from agent import review
from tests.unit.agent.conftest import CV_NEW, QUERY_ID, new_state, plan
from tests.unit.glue.conftest import db as db

pytestmark = pytest.mark.pg


def _row() -> dict[str, Any]:
    state = new_state(plan=plan("q", question_type="revision_history"))
    state.revision_steps = [{"clause_ver_id": CV_NEW, "edge_confidence": 0.5}]
    state.final = {
        "type": "final",
        "cannot_answer": False,
        "citations": [{"n": 1, "clause_ver_id": CV_NEW, "quote": "중대한 일탈이 발생한 경우"}],
    }
    rows = review.items(state)
    assert len(rows) == 1
    return rows[0]


def test_insert_as_logwriter_once_and_no_read(db: Any) -> None:
    row = _row()
    db.execute("RESET ROLE")
    db.execute("SET ROLE rqa_logwriter")
    try:
        assert db.execute(review.INSERT_SQL, row) == 1
        assert db.execute(review.INSERT_SQL, row) == 0  # ON CONFLICT DO NOTHING (primary key id)
        with pytest.raises(Exception, match="permission denied"):
            db.query("SELECT id FROM review.item")
    finally:
        db.execute("RESET ROLE")
        db.execute("SET ROLE rqa_etl")
    rows = db.query("SELECT kind, reason, run_id, confidence, payload FROM review.item")
    assert len(rows) == 1
    got = rows[0]
    assert (got["kind"], got["reason"]) == ("revision", review.REASON_REVISION)
    assert got["run_id"] == "qa-2026-03-01"
    assert got["payload"]["target"] == QUERY_ID

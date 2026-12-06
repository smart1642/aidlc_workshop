"""`app.query_log` INSERT on PostgreSQL as `rqa_logwriter` (INSERT only, 09 8.3)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from agent import query_log
from agent.flow import run
from tests.unit.agent.conftest import QUERY_ID, fixed_wiring, make_request
from tests.unit.glue.conftest import db as db

pytestmark = pytest.mark.pg


def _row() -> dict[str, Any]:
    wiring, _, _ = fixed_wiring()
    state = run(
        make_request("제12조의2에 따른 중대한 일탈 보고 기준은?"), wiring.deps, lambda e: None
    )
    return query_log.row(state, {"compose": {"model_id": "m", "prompt_version": "compose@1"}})


def test_insert_as_logwriter_and_read_back(db: Any) -> None:
    db.execute("RESET ROLE")
    db.execute("SET ROLE rqa_logwriter")
    try:
        assert db.execute(query_log.INSERT_SQL, _row()) == 1
        with pytest.raises(Exception, match="permission denied"):
            db.query("SELECT id FROM app.query_log")
        with pytest.raises(Exception, match=r"duplicate key|permission denied"):
            db.execute(query_log.INSERT_SQL, _row())
    finally:
        db.execute("RESET ROLE")
        db.execute("SET ROLE rqa_etl")
    db.execute("RESET ROLE")
    rows = db.query("SELECT * FROM app.query_log")
    db.execute("SET ROLE rqa_etl")
    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == QUERY_ID
    assert row["citations"]["items"][0]["n"] == 1
    assert row["model_cfg"]["compose"]["prompt_version"] == "compose@1"
    assert json.dumps(row["intent"], ensure_ascii=False).count("as_of_source") == 1

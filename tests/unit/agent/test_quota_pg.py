"""Q18 daily count SQL of the web on PostgreSQL as `rqa_app` (11-web.md 11, migration 0120)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pytest

from agent import query_log
from agent.flow import run
from rqa_common.errors import QuotaExceededDailyError
from rqa_web.services import quota
from tests.unit.agent.conftest import fixed_wiring, make_request
from tests.unit.glue.conftest import db as db

pytestmark = pytest.mark.pg
NOW = datetime(2026, 12, 6, 3, 0, tzinfo=timezone.utc)  # noqa: UP017 - 12:00 KST


def _insert(db: Any, query_id: str, sub: str, ts: str) -> None:
    wiring, _, _ = fixed_wiring()
    state = run(make_request("제12조의2 기준은?"), wiring.deps, lambda e: None)
    row = query_log.row(state, {})
    row.update(id=query_id, user_sub=sub)
    db.execute(query_log.INSERT_SQL, row)
    db.execute(
        "UPDATE app.query_log SET ts = CAST(:ts AS timestamptz) WHERE id = :id",
        {"ts": ts, "id": query_id},
    )


def test_count_as_rqa_app_uses_seoul_day_and_the_index(db: Any) -> None:
    db.execute("RESET ROLE")
    _insert(db, "q-1", "user-1", "2026-12-05T15:00:00+00:00")  # 00:00 KST today
    _insert(db, "q-2", "user-1", "2026-12-05T14:59:59+00:00")  # 23:59:59 KST yesterday
    _insert(db, "q-3", "user-2", "2026-12-06T01:00:00+00:00")
    index = db.query("SELECT indexdef FROM pg_indexes WHERE indexname = 'query_log_user_ts_idx'")
    assert "(user_sub, ts DESC)" in index[0]["indexdef"]
    db.execute("SET ROLE rqa_app")
    try:
        assert quota.used_today(db, "user-1", NOW) == 1
        assert quota.used_today(db, "user-2", NOW) == 1
        assert quota.used_today(db, "nobody", NOW) == 0
        with pytest.raises(QuotaExceededDailyError):
            quota.check(db, "user-1", 1, NOW)
    finally:
        db.execute("RESET ROLE")
        db.execute("SET ROLE rqa_etl")

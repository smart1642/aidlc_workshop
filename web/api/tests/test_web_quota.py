"""Q18 daily request cap of POST /api/chat (11-web.md 11, D-057 · D-103 · D-154)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

import pytest
from web_helpers import SESSION, Env

from rqa_common.errors import ConfigError, QuotaExceededDailyError, UnavailableError
from rqa_web.services import quota


class CountSql:
    """Answers the count query from a list of (sub, ts) rows like app.query_log."""

    def __init__(self, rows: Sequence[tuple[str, datetime]] = (), fail: bool = False) -> None:
        self.rows = list(rows)
        self.fail = fail
        self.calls: list[Mapping[str, Any]] = []

    def query(self, sql: str, params: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
        assert sql == quota.COUNT_SQL
        p = dict(params or {})
        self.calls.append(p)
        if self.fail:
            raise RuntimeError("DatabaseResumingException")
        since = datetime.fromisoformat(p["since"])
        return [{"n": sum(1 for sub, ts in self.rows if sub == p["sub"] and ts >= since)}]


def _post(env: Env, sub: str = "user-1") -> Any:
    return env.client(sub).post("/api/chat", json={"session_id": SESSION, "question": "질문"})


def test_day_start_is_seoul_midnight_in_utc() -> None:
    # 2026-12-06 14:59 UTC = 23:59 KST of the 6th; 15:00 UTC = 00:00 KST of the 7th
    assert quota.day_start(datetime(2026, 12, 6, 14, 59, tzinfo=UTC)) == datetime(
        2026, 12, 5, 15, 0, tzinfo=UTC
    )
    assert quota.day_start(datetime(2026, 12, 6, 15, 0, tzinfo=UTC)) == datetime(
        2026, 12, 6, 15, 0, tzinfo=UTC
    )


def test_check_counts_only_this_sub_and_this_seoul_day() -> None:
    now = datetime(2026, 12, 6, 3, 0, tzinfo=UTC)  # 12:00 KST
    rows = [
        ("u", datetime(2026, 12, 5, 15, 0, tzinfo=UTC)),  # 00:00 KST today: counts
        ("u", datetime(2026, 12, 5, 14, 59, tzinfo=UTC)),  # yesterday KST
        ("other", datetime(2026, 12, 6, 1, 0, tzinfo=UTC)),
    ]
    assert quota.check(CountSql(rows), "u", 2, now) == 1
    with pytest.raises(QuotaExceededDailyError):
        quota.check(CountSql(rows), "u", 1, now)


def test_check_failures_are_never_a_pass() -> None:
    with pytest.raises(UnavailableError):
        quota.check(CountSql(fail=True), "u", 200)
    with pytest.raises(ConfigError):
        quota.check(CountSql(), "u", 0)

    class Empty:
        def query(self, sql: str, params: Any = None) -> list[dict[str, Any]]:
            return []

    assert quota.used_today(Empty(), "u") == 0


def test_chat_under_the_cap_streams_and_over_the_cap_is_429() -> None:
    env = Env(limits={"web.daily_requests_per_sub": 2})
    now = datetime.now(UTC)
    sql = CountSql([("user-1", now)])
    env.deps.sql = lambda: sql
    r = _post(env)
    assert r.status_code == 200
    assert sql.calls[-1]["sub"] == "user-1"  # from the verified token
    sql.rows.append(("user-1", now))  # the Runtime wrote the row of that request
    r = _post(env)
    assert r.status_code == 429
    body = r.json()["error"]
    assert body["code"] == "QUOTA_EXCEEDED_DAILY"
    assert "retryable" not in body
    assert r.headers["x-query-id"]
    assert _post(env, sub="user-2").status_code == 200  # another sub has its own count


def test_chat_count_failure_is_503_and_runtime_not_called() -> None:
    env = Env()
    env.deps.sql = lambda: CountSql(fail=True)
    called: list[int] = []

    def runtime() -> Any:
        called.append(1)
        raise AssertionError("the Runtime must not be called")

    env.deps.runtime = runtime
    r = _post(env)
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "UNAVAILABLE"
    assert called == []


def test_default_limit_is_the_threshold_value() -> None:
    env = Env()
    assert env.deps.daily_limit() == 200

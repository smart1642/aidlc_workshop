"""Daily request cap of `POST /api/chat` (11-web.md 11, 13-infra-security-ops.md 8.2, D-057).

D-103: this is the only daily cap of the system.

One cap only: `web.daily_requests_per_sub` (start value 200) requests per Cognito `sub` per
Asia/Seoul day. The count is the number of `app.query_log` rows of that `sub` since Seoul
midnight: the Runtime writes one row per request whatever its end event (09-retrieval-agent.md
8.3), so rows = requests. Over the cap -> 429 `QUOTA_EXCEEDED_DAILY`, before the Runtime is called.

The count reads Aurora with `rqa/aurora-app` (SELECT on `app`). A failed count is not a pass:
the request gets 503 `UNAVAILABLE` (retryable), because the cap is the cost guard of the web
(D-154). `user_sub` comes from the verified token only (GR-33), never from the body.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from typing import Any

from rqa_common.dates import KST
from rqa_common.errors import ConfigError, QuotaExceededDailyError, UnavailableError
from rqa_common.logging import get_logger

COUNT_SQL = (
    "SELECT count(*) AS n FROM app.query_log"
    " WHERE user_sub = :sub AND ts >= CAST(:since AS timestamptz)"
)
_log = get_logger("web.api")
UTC_TZ = timezone(timedelta(0))  # mypy targets 3.10 (no datetime.UTC), D-109


def day_start(now: datetime | None = None) -> datetime:
    """Seoul midnight of `now` (aware, default now), as UTC."""
    moment = (now or datetime.now(UTC_TZ)).astimezone(KST)
    return datetime.combine(moment.date(), time(0), tzinfo=KST).astimezone(UTC_TZ)


def used_today(sql: Any, sub: str, now: datetime | None = None) -> int:
    """`app.query_log` rows of `sub` since Seoul midnight (0 when the query returns no row)."""
    rows = sql.query(COUNT_SQL, {"sub": sub, "since": day_start(now).isoformat()})
    return int(rows[0]["n"]) if rows else 0


def check(sql: Any, sub: str, limit: int, now: datetime | None = None) -> int:
    """Requests already used today. QuotaExceededDailyError when `limit` are used; a failed
    count -> UnavailableError (never a silent pass); a limit below 1 -> ConfigError."""
    if limit < 1:
        raise ConfigError("web.daily_requests_per_sub must be at least 1", hint="thresholds")
    try:
        used = used_today(sql, sub, now)
    except Exception as e:
        _log.event("quota_count_failed", level="WARN", error_type=type(e).__name__)
        raise UnavailableError("daily request count failed") from e
    if used >= limit:
        _log.event("quota_exceeded", level="WARN", user_sub=sub, used=used, limit=limit)
        raise QuotaExceededDailyError("daily request limit reached")
    return used

"""Registry reads of the web API (04-data-model.md 3.3 · 3.6, 11-web.md 2.4 · 2.6, D-102).

- `CollectedAt.get()`: the collection date shown under the screens. `RUN` / `LATEST_INGEST` ->
  `RUN#{manifest_run_id}` / `META` (two GetItems) -> `finished_at` as an Asia/Seoul date.
  Cached in the Lambda for `web.collected_at_cache_s`; a failed read is None (login goes on).
- `result_csv(run_id)`: the 18-column CSV of one collect run through
  `rqa_common.collect_result` (one GSI2 Query). No run at all -> None (HTTP 204); a run with 0
  rows -> header only.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from rqa_common import collect_result
from rqa_common.errors import RqaError
from rqa_common.logging import get_logger
from rqa_common.ports import Registry

KST = timezone(timedelta(hours=9))
UTC_TZ = timezone(timedelta(0))  # mypy targets 3.10 (no datetime.UTC), D-109
LOG = get_logger("web.api")


def kst_date(timestamp: str) -> str | None:
    """ISO-8601 time (Z or offset; naive = UTC) -> `YYYY-MM-DD` in Asia/Seoul, else None."""
    try:
        moment = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC_TZ)
    return moment.astimezone(KST).date().isoformat()


def collected_at(registry: Registry) -> str | None:
    latest = registry.get("RUN", "LATEST_INGEST")
    manifest_run = (latest or {}).get("manifest_run_id")
    if not manifest_run:
        return None
    meta = registry.get("RUN#" + str(manifest_run), "META")
    finished = (meta or {}).get("finished_at")
    return kst_date(str(finished)) if finished else None


class CollectedAt:
    def __init__(
        self,
        registry: Callable[[], Registry],
        *,
        ttl_s: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._registry = registry
        self.ttl_s = ttl_s
        self._clock = clock
        self._value: str | None = None
        self._at: float | None = None

    def get(self) -> str | None:
        if self._at is not None and self._clock() - self._at < self.ttl_s:
            return self._value
        try:
            value = collected_at(self._registry())
        except (RqaError, OSError, KeyError, TypeError, ValueError) as e:
            LOG.event("web.collected_at_failed", level="WARN", error=type(e).__name__)
            return None  # not cached: the next request tries again
        self._value, self._at = value, self._clock()
        return value


@dataclass(frozen=True)
class ResultCsv:
    run_id: str
    rows: int
    body: bytes


def run_exists(registry: Registry, run_id: str) -> bool:
    return registry.get("RUN#" + run_id, "META") is not None


def result_csv(
    registry: Registry, run_id: str | None, today: date | None = None
) -> ResultCsv | None:
    run = run_id or collect_result.latest_run_id(registry)
    if not run or (run_id and not run_exists(registry, run_id)):
        return None
    rows = collect_result.rows_for_run(run, registry=registry, today=today)
    return ResultCsv(run_id=run, rows=len(rows), body=collect_result.to_csv(rows))

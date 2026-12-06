"""Registry reads of the web API (04-data-model.md 3.3 · 3.6, 11-web.md 2.4 · 2.6, D-102).

- `CollectedAt.get()`: the collection date shown under the screens. `RUN` / `LATEST_INGEST` ->
  `RUN#{manifest_run_id}` / `META` (two GetItems) -> `finished_at` as an Asia/Seoul date.
  Cached in the Lambda for `web.collected_at_cache_s`; a failed read is None (login goes on).
- `result_csv(run_id)`: the 18-column CSV of one collect run through
  `rqa_common.collect_result` (one GSI2 Query). No run at all -> None (HTTP 204); a run with 0
  rows -> header only.
- `result_rows(run_id, filter)`: `GET /api/collect/results` (WB-10, Q15): the same row values as
  the CSV (`collect_result.result_row`), filtered by agency (the registry `source`), status and
  check code, each row with `source` and its version history (`VER#` items of the document,
  newest first, one Query per row). The filter and the CSV share the row function, so a filtered
  row equals its CSV row (D-169).
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from rqa_common import collect_result, ids
from rqa_common.enums import CheckNeeded, CollectStatus, values
from rqa_common.errors import InvalidError, RqaError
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


# --- WB-10: result rows as JSON with the version history (11-web.md 9 #1, 05-contracts.md 9.2) ---

CHECK_ANY = "any"  # `?check=any`: rows with any check_needed code
SOURCE_RE = re.compile(r"^[A-Z][A-Z0-9_-]{1,31}$")
HISTORY_KEYS = (
    "version_id",
    "version_label",
    "doc_status",
    "date_basis",
    "enacted_date",
    "effective_date",
    "revised_date",
    "reason_summary",
    "revision_counts",
)


@dataclass(frozen=True)
class RowFilter:
    """`?agency=&status=&check=` of `GET /api/collect/results` (each optional)."""

    agency: str | None = None
    status: str | None = None
    check: str | None = None

    @classmethod
    def of(cls, agency: str | None, status: str | None, check: str | None) -> RowFilter:
        if agency and not SOURCE_RE.match(agency):
            raise InvalidError("unknown agency", hint="agency")
        if status and status not in values(CollectStatus):
            raise InvalidError("unknown status", hint="status")
        if check and check != CHECK_ANY and check not in values(CheckNeeded):
            raise InvalidError("unknown check", hint="check")
        return cls(agency or None, status or None, check or None)

    def keep(self, source: str, row: dict[str, Any]) -> bool:
        if self.agency and source != self.agency:
            return False
        if self.status and row["status"] != self.status:
            return False
        if self.check == CHECK_ANY:
            return bool(row["check_needed"])
        return not self.check or row["check_needed"] == self.check


def source_of(pk: str) -> str:
    """`DOC#{source}#{doc_id}` -> source."""
    parts = pk.split("#")
    return parts[1] if len(parts) >= 3 else ""


def _date(value: Any) -> str | None:
    """Registry YYYYMMDD number -> `YYYY-MM-DD` (sentinels kept, 05-contracts.md 1.1)."""
    try:
        return ids.ymd_str(int(value)) if value not in (None, "") else None
    except (TypeError, ValueError, InvalidError):
        return None


def _plain(value: Any) -> Any:
    """DynamoDB numbers (Decimal) inside maps -> int / float for JSON."""
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    return value


def version_history(registry: Registry, pk: str) -> list[dict[str, Any]]:
    """The `VER#` items of one document, newest first (`version_ord`, then `valid_from`)."""
    items = registry.query(pk, "VER#")
    out = []
    for item in items:
        entry: dict[str, Any] = {k: _plain(item.get(k)) for k in HISTORY_KEYS}
        entry["valid_from"] = _date(item.get("valid_from"))
        entry["valid_to"] = _date(item.get("valid_to"))
        entry["sort"] = (int(item.get("version_ord") or 0), int(item.get("valid_from") or 0))
        out.append(entry)
    out.sort(key=lambda e: e.pop("sort"), reverse=True)
    return out


def result_rows(
    registry: Registry,
    run_id: str | None,
    row_filter: RowFilter,
    today: date | None = None,
) -> tuple[str | None, list[dict[str, Any]]]:
    """(run, rows): the CSV rows of the run (same `result_row` values as the CSV), filtered,
    each with `source` and `history`. No run -> (None, [])."""
    run = run_id or collect_result.latest_run_id(registry)
    if not run or (run_id and not run_exists(registry, run_id)):
        return None, []
    day = today or collect_result.today_kst()
    out = []
    items = registry.query(run, index=collect_result.INDEX)
    for res in sorted(items, key=lambda r: str(r.get("site_code", ""))):
        pk = str(res["PK"])
        linked = str(res.get("linked_sk") or "")
        version = registry.get(pk, linked) if linked else None
        row = collect_result.result_row(res, version, day)
        source = source_of(pk)
        if not row_filter.keep(source, row):
            continue
        row["source"] = source
        row["history"] = version_history(registry, pk)
        out.append(row)
    return run, out

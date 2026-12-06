"""Which documents a run fetches (06-collect-dates.md 14.1, Q04 · CL-15).

- `cycle` (sources.yaml, `daily` · `weekly` · `monthly`): a scheduled run (`trigger = schedule`)
  fetches a document again only when that many days (KST dates) passed since `DOC.last_checked_at`.
  Other runs (people's `manual` runs, `backfill`) fetch everything; a source without `cycle` too.
- `rate_limit.per_run_max`: at most this many documents of a source per run, the ones checked
  longest ago (never checked first). The rest go to the next run.

Both mark the item `skip` (`not_due` · `deferred`) so it takes the no-request path (wait 0, no
browser) and its result row copies the previous one as `UNCHANGED` (1 input row = 1 result row).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime
from typing import Any

from rqa_common.enums import Cycle, Trigger

from . import core
from .core import R

CYCLE_DAYS = {Cycle.DAILY.value: 1, Cycle.WEEKLY.value: 7, Cycle.MONTHLY.value: 30}


def _kst_day(iso: str) -> date | None:
    try:
        moment = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        return None
    return moment.astimezone(core.KST).date()


def is_due(cycle: str | None, last_checked_at: str | None, now: datetime) -> bool:
    """True when the document should be fetched in a scheduled run."""
    days = CYCLE_DAYS.get(str(cycle or ""))
    last = _kst_day(str(last_checked_at or ""))
    if days is None or last is None:
        return True
    return (now.astimezone(core.KST).date() - last).days >= days


def mark(
    items: Sequence[dict[str, Any]],
    cfg: Mapping[str, Any],
    doc_of: Callable[[Mapping[str, Any]], Mapping[str, Any] | None],
    *,
    trigger: str,
    now: datetime,
) -> None:
    """Set `skip` = not_due / deferred on the items of one source (in place)."""
    cycle = cfg.get("cycle")
    cap = (cfg.get("rate_limit") or {}).get("per_run_max")
    open_items = [i for i in items if not i.get("skip")]
    if not open_items or (not cap and (trigger != Trigger.SCHEDULE.value or not cycle)):
        return
    checked: dict[int, str] = {}
    for item in open_items:
        doc = doc_of(item) or {}
        checked[id(item)] = str(doc.get("last_checked_at") or "")
        if trigger == Trigger.SCHEDULE.value and not is_due(cycle, checked[id(item)], now):
            item["skip"] = R.NOT_DUE
    if not cap:
        return
    left = [i for i in open_items if not i.get("skip")]
    left.sort(key=lambda i: checked[id(i)])  # "" (never checked) first; stable otherwise
    for item in left[int(cap) :]:
        item["skip"] = R.DEFERRED

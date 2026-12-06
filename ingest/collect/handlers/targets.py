"""`rqa-collect-targets` (06-collect-dates.md 5.1 · 6.1): check, join, list the document items.

Output `{run_id, trigger, targets_key, sources_key, sources:[{source, n, run_id, targets_key}],
expected_count, start_ingest}`; the item list is staging/crawl/run_id=…/targets.json and the
source list (the ItemReader of the Download Distributed Map, Q04 14.1) sources.json beside it.

Q04 (14.1): a Scheduler start (`trigger = schedule`, no `run_id`) builds nothing. It returns
`{handoff: {run_id, input}}` with run_id = `collect-YYYY-MM-DD` (Asia/Seoul date of the
scheduled time); the state machine starts itself again under that execution name, so a second
start on the same day is refused by name. The scheduled run reads every row of
config/targets_public.csv.
Errors (schema, unknown site_code/source, version_of without a row, wrong account) raise: the
state machine's Catch ends the run as COLLECT_FAILED.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from typing import Any

from rqa_common import ids, s3keys
from rqa_common.config import bundle_path
from rqa_common.errors import ConfigError, ForbiddenError, InvalidError

from ..targets import build_targets, read_rows
from .deps import Deps, from_env, iso

SCHEDULE = "schedule"
TARGETS_CSV = "config/targets_public.csv"
# Asia/Seoul has no daylight saving time: a fixed +09:00 needs no tz database in the Lambda
SEOUL = timezone(timedelta(hours=9))


def targets_key(run_id: str) -> str:
    return s3keys.staging_prefix("crawl", run_id) + "targets.json"


def sources_key(run_id: str) -> str:
    return s3keys.staging_prefix("crawl", run_id) + "sources.json"


def scheduled_run_id(scheduled_time: str | None, now: datetime) -> str:
    """`collect-YYYY-MM-DD` of the Seoul date of the Scheduler's `scheduled-time` (or now)."""
    moment = now
    if scheduled_time:
        try:
            moment = datetime.fromisoformat(scheduled_time.replace("Z", "+00:00"))
        except ValueError as e:
            raise InvalidError("scheduled_time is not an ISO 8601 time") from e
        if moment.tzinfo is None:
            raise InvalidError("scheduled_time needs a time zone")
    return ids.check("run_id", "collect-" + moment.astimezone(SEOUL).strftime("%Y-%m-%d"))


def handoff(event: Mapping[str, Any], deps: Deps) -> dict[str, Any]:
    """A Scheduler start: the input of the run under the execution name of the day."""
    run_id = scheduled_run_id(event.get("scheduled_time"), deps.now())
    return {
        "handoff": {
            "run_id": run_id,
            "input": {
                "run_id": run_id,
                "trigger": SCHEDULE,
                "start_ingest": bool(event.get("start_ingest", True)),
            },
        }
    }


def _rows(event: Mapping[str, Any], deps: Deps) -> list[dict[str, str]]:
    if event.get("input_csv"):
        key = str(event["input_csv"])
        if not key.startswith("manifests/input/") or ".." in key:
            raise InvalidError("input_csv must be a key under manifests/input/")
        return read_rows(deps.store.objects.get(key))
    wanted = set(event.get("doc_ids") or [])
    if not wanted and event.get("trigger") == SCHEDULE:  # Q04 14.1: every row
        return read_rows(bundle_path(TARGETS_CSV).read_bytes())
    if not wanted:
        raise InvalidError("the run input needs input_csv or doc_ids")
    docs = [d for d in deps.cfg.docs_by_id.values() if d["doc_id"] in wanted]
    missing = wanted - {d["doc_id"] for d in docs}
    if missing:
        raise ConfigError("doc_ids not in sources.yaml: " + ", ".join(sorted(missing)))
    sites = {d["site_code"] for d in docs}
    every = read_rows(bundle_path(TARGETS_CSV).read_bytes())
    return [r for r in every if r["site_code"] in sites]


def run(event: Mapping[str, Any], deps: Deps) -> dict[str, Any]:
    if event.get("trigger") == SCHEDULE and not event.get("run_id"):
        return handoff(event, deps)
    run_id = ids.check("run_id", str(event.get("run_id", "")))
    trigger = str(event.get("trigger") or "manual")
    account = event.get("target_account")
    if account and str(account) != deps.account_id():
        raise ForbiddenError("target_account does not match the caller account")
    rows = _rows(event, deps)
    t = build_targets(deps.cfg, rows, browser=deps.browser)
    key = targets_key(run_id)
    started = iso(deps.now())
    for item in t.items:
        item.update(run_id=run_id, trigger=trigger)
    deps.store.put_json(
        key,
        {
            "run_id": run_id,
            "trigger": trigger,
            "started_at": started,
            "target_account": account,
            "start_ingest": bool(event.get("start_ingest", True)),
            "items": t.items,
            "dups": t.dups,
            "rows": t.rows,
            "user_agent_contact_missing": deps.user_agent()[1],
        },
    )
    sources = [{**s, "run_id": run_id, "targets_key": key} for s in t.sources()]
    deps.store.put_json(sources_key(run_id), sources)
    return {
        "run_id": run_id,
        "trigger": trigger,
        "targets_key": key,
        "sources_key": sources_key(run_id),
        "sources": sources,
        "expected_count": t.expected_count,
        "start_ingest": bool(event.get("start_ingest", True)),
    }


def handler(event: Mapping[str, Any], context: Any = None) -> dict[str, Any]:
    return run(event, from_env())

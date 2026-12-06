"""`rqa-collect-targets` (06-collect-dates.md 5.1 · 6.1): check, join, list the document items.

Output `{run_id, trigger, targets_key, sources:[{source, n, run_id, targets_key}],
expected_count, start_ingest}`; the item list is staging/crawl/run_id=…/targets.json.
Errors (schema, unknown site_code/source, version_of without a row, wrong account) raise: the
state machine's Catch ends the run as COLLECT_FAILED.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from rqa_common import ids, s3keys
from rqa_common.config import bundle_path
from rqa_common.errors import ConfigError, ForbiddenError, InvalidError

from ..targets import build_targets, read_rows
from .deps import Deps, from_env, iso


def targets_key(run_id: str) -> str:
    return s3keys.staging_prefix("crawl", run_id) + "targets.json"


def _rows(event: Mapping[str, Any], deps: Deps) -> list[dict[str, str]]:
    if event.get("input_csv"):
        key = str(event["input_csv"])
        if not key.startswith("manifests/input/") or ".." in key:
            raise InvalidError("input_csv must be a key under manifests/input/")
        return read_rows(deps.store.objects.get(key))
    wanted = set(event.get("doc_ids") or [])
    if not wanted:
        raise InvalidError("the run input needs input_csv or doc_ids")
    docs = [d for d in deps.cfg.docs_by_id.values() if d["doc_id"] in wanted]
    missing = wanted - {d["doc_id"] for d in docs}
    if missing:
        raise ConfigError("doc_ids not in sources.yaml: " + ", ".join(sorted(missing)))
    sites = {d["site_code"] for d in docs}
    every = read_rows(bundle_path("config/targets_public.csv").read_bytes())
    return [r for r in every if r["site_code"] in sites]


def run(event: Mapping[str, Any], deps: Deps) -> dict[str, Any]:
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
    return {
        "run_id": run_id,
        "trigger": trigger,
        "targets_key": key,
        "sources": [{**s, "run_id": run_id, "targets_key": key} for s in t.sources()],
        "expected_count": t.expected_count,
        "start_ingest": bool(event.get("start_ingest", True)),
    }


def handler(event: Mapping[str, Any], context: Any = None) -> dict[str, Any]:
    return run(event, from_env())

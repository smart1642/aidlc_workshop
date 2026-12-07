"""`rqa-collect-discover` (06-collect-dates.md 6.2): one source's items, ready to download.

http: robots.txt of every allowed host once per run (copy under staging/crawl/run_id=…/robots/),
Disallow -> skip robots_disallow, unreadable -> skip robots_unreachable. API rows: law id and
date fields from the national law Open API (not robots-checked). Every item gets `wait_s`
(5.2): ceil(max(min_interval_s, Crawl-delay)) capped at collect.crawl_delay_max_s, 0 if skipped.
Q04 (14.1): first `cycle` (scheduled runs) and `rate_limit.per_run_max` mark items `not_due` /
`deferred` (ingest/collect/due.py); those are not requested at all.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .. import core, due
from ..http import TransportError
from ..lawapi import ApiError
from ..pipeline import API_NOT_CONFIGURED, robots_for
from ..store import doc_pk
from .deps import Deps, from_env


def run(event: Mapping[str, Any], deps: Deps) -> dict[str, Any]:
    source = str(event["source"])
    data = deps.store.get_json(str(event["targets_key"]))
    run_id, trigger = data["run_id"], data["trigger"]
    items = [i for i in data["items"] if i["source"] == source]
    cfg = deps.cfg.source_cfg(source)
    due.mark(  # Q04 (14.1): cycle (scheduled runs) and rate_limit.per_run_max
        items,
        cfg,
        lambda i: deps.store.registry.get(doc_pk(i["source"], i["doc_id"]), "DOC"),
        trigger=trigger,
        now=deps.now(),
    )
    ctx = deps.context(run_id, trigger, source)
    cap = deps.thresholds.get_int("collect.crawl_delay_max_s")
    interval = float((cfg.get("rate_limit") or {}).get("min_interval_s", 0.4))
    law = None
    if any(i.get("api_kind") and not i.get("skip") for i in items):
        law = deps.law_api(source)
    if any(not i.get("skip") and not i.get("api_kind") for i in items):
        for host in cfg["allowed_domains"]:
            robots_for(ctx, host)
    out = []
    for item in items:
        item = dict(item)
        delay = None
        if not item.get("skip") and item.get("api_kind"):
            if law is None:
                item["skip"] = API_NOT_CONFIGURED
            else:
                try:
                    item["api_id"], item["api_fields"] = law.resolve(
                        item["api_kind"],
                        item.get("title") or "",
                        item["url"],
                        item.get("api_params"),
                    )
                except ApiError as e:
                    item["skip"] = e.reason
                except TransportError:
                    pass  # download resolves again and records the transport failure
        elif not item.get("skip"):
            host = core.host_of(item["url"])
            # a host outside allowed_domains is not asked for robots: download quarantines it
            rules = robots_for(ctx, host) if host in cfg["allowed_domains"] else None
            if rules is not None and rules.unreachable:
                item["skip"] = core.R.ROBOTS_UNREACHABLE
            elif (
                rules is not None
                and not rules.allowed(item["url"])
                and not item.get("robots_override")  # a reviewed exception (14.2, H-28)
            ):
                item["skip"] = core.R.ROBOTS_DISALLOW
            elif rules is not None:
                delay = rules.crawl_delay
        item["wait_s"] = core.wait_seconds(interval, delay, cap=cap, skip=bool(item.get("skip")))
        out.append(item)
    return {"source": source, "status": "OK", "items": out}


def handler(event: Mapping[str, Any], context: Any = None) -> dict[str, Any]:
    return run(event, from_env())

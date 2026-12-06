"""Revision status screen (11-web.md 9 #5 · 10, WB-15, D-169): registry reads only.

`GET /api/revisions` = the latest collect run (`RUN`/`LATEST` -> `RUN#{run}`/`META`), the latest
load (`RUN`/`LATEST_INGEST` -> its `META`), per-source status of the collect run's result rows and,
as the paged `items`, the rows of that run that found a new version (`NEW` / `CHANGED`).

Per-source status (D-169): `ok` = NEW · CHANGED · UNCHANGED, `failed` = ERROR · NOT_FOUND,
`blocked` = BLOCKED · QUARANTINED, `structure_changed` = rows whose collect `reason` says the
page no longer looks like before (`shrink` · `block_pattern` · `hub_mapping_missing`, 06 14.2).
Reads: 4 GetItems + one GSI2 Query (no table scan).
"""

from __future__ import annotations

from typing import Any

from rqa_common import collect_result
from rqa_common.ports import Registry
from rqa_web.paging import Page
from rqa_web.services.registry import plain, source_of

OK = frozenset({"NEW", "CHANGED", "UNCHANGED"})
FAILED = frozenset({"ERROR", "NOT_FOUND"})
BLOCKED = frozenset({"BLOCKED", "QUARANTINED"})
NEW_VERSION = frozenset({"NEW", "CHANGED"})
STRUCTURE_REASONS = frozenset({"shrink", "block_pattern", "hub_mapping_missing"})
META_KEYS = (
    "result_code",
    "started_at",
    "finished_at",
    "trigger",
    "counts",
    "manifest_run_id",
)
ROW_KEYS = (
    "site_code",
    "row_status",
    "reason",
    "version_name",
    "effective_date",
    "revised_date",
    "check_needed",
    "source_url",
    "reason_summary",
    "fetched_at",
)


def _meta(registry: Registry, pointer_sk: str) -> dict[str, Any] | None:
    pointer = registry.get("RUN", pointer_sk)
    run_id = (pointer or {}).get("run_id")
    if not run_id:
        return None
    meta = registry.get("RUN#" + str(run_id), "META") or {}
    out: dict[str, Any] = {"run_id": str(run_id)}
    for key in META_KEYS:
        if key in meta:
            out[key] = plain(meta[key])
    return out


def _empty(source: str) -> dict[str, Any]:
    return {"source": source, "rows": 0, "ok": 0, "failed": 0, "blocked": 0, "new_versions": 0,
            "structure_changed": 0}  # fmt: skip


def revisions(registry: Registry, page: Page) -> dict[str, Any]:
    collect = _meta(registry, "LATEST")
    ingest = _meta(registry, "LATEST_INGEST")
    rows = registry.query(collect["run_id"], index=collect_result.INDEX) if collect else []
    sources: dict[str, dict[str, Any]] = {}
    recent = []
    for res in sorted(rows, key=lambda r: str(r.get("site_code", ""))):
        source = source_of(str(res.get("PK", "")))
        status = str(res.get("row_status") or "")
        s = sources.setdefault(source, _empty(source))
        s["rows"] += 1
        s["ok"] += status in OK
        s["failed"] += status in FAILED
        s["blocked"] += status in BLOCKED
        s["structure_changed"] += str(res.get("reason") or "") in STRUCTURE_REASONS
        if status in NEW_VERSION:
            s["new_versions"] += 1
            recent.append({"source": source, **{k: plain(res.get(k)) for k in ROW_KEYS}})
    return {
        "collect": collect,
        "ingest": ingest,
        "sources": [sources[k] for k in sorted(sources)],
        **page.slice(recent),
    }

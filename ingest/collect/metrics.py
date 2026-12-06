"""Collect EMF metrics per source (CL-16, 06-collect-dates.md 14.6, 03-architecture.md 6.2).

`rqa-collect-finalize` writes one EMF line per source (namespace `RQA`, dimension `source`) with
the counts of the run: `discovered` (input rows of the source), `new`, `changed`, `unchanged`,
`failed` (ERROR + NOT_FOUND), `quarantined`, `blocked`, `ai_assisted`. The dashboard of
`RqaObservability` reads these names. `download_ms`, `bytes` and `freshness_hours` are not in the
result rows finalize sees; they come with the Scheduler PR (H-43), where their alarms start.

A metrics failure never changes the run: it is logged and the run goes on.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from rqa_common.logging import RqaLogger, get_logger

STATUS_METRIC = {
    "NEW": "new",
    "CHANGED": "changed",
    "UNCHANGED": "unchanged",
    "QUARANTINED": "quarantined",
    "BLOCKED": "blocked",
    "ERROR": "failed",
    "NOT_FOUND": "failed",
}
METRICS = (
    "discovered",
    "new",
    "changed",
    "unchanged",
    "failed",
    "quarantined",
    "blocked",
    "ai_assisted",
)
_log = get_logger("collect.finalize")


def per_source(
    items: Sequence[Mapping[str, Any]], results: Sequence[Mapping[str, Any]]
) -> dict[str, dict[str, int]]:
    """{source: {metric: count}}; every source of the input rows appears, zeros included."""
    out: dict[str, dict[str, int]] = {}
    for item in items:
        row = out.setdefault(str(item["source"]), dict.fromkeys(METRICS, 0))
        row["discovered"] += 1
    for r in results:
        if r.get("dup_of"):  # a copied row is not a second download
            continue
        row = out.setdefault(str(r.get("source") or "unknown"), dict.fromkeys(METRICS, 0))
        name = STATUS_METRIC.get(str(r.get("status")))
        if name:
            row[name] += 1
        if r.get("ai_assisted"):
            row["ai_assisted"] += 1
    return out


def emit(
    items: Sequence[Mapping[str, Any]],
    results: Sequence[Mapping[str, Any]],
    *,
    run_id: str,
    log: RqaLogger | None = None,
) -> int:
    """One EMF line per source; returns the number of lines written (0 on failure)."""
    logger = (log or _log).bind(run_id=run_id)
    try:
        counts = per_source(items, results)
        for source, values in sorted(counts.items()):
            logger.metrics(values, dimensions={"source": source})
    except Exception as e:  # metrics never stop the run
        logger.event("collect_metrics_failed", level="WARN", error_type=type(e).__name__)
        return 0
    return len(counts)

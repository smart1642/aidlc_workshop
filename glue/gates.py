"""Load gates of the 2nd phase (07-parse-ingest-kb.md 17.1, 08-graph.md 11.1, Q09, D-076).

Two run-level stop devices share one shrink rule (`shrunk`): a count that falls by more than
max(ratio x previous, floor rows) from the previous run holds the run (`LOAD_HELD`):

- KB count gate (PI-14): live `meta.clause` rows (`final` + `draft`) per source at the end of
  curated-build against the baseline of the last run that was not held. The state machine then
  skips `StartIngestionJob` and ends with `LOAD_HELD`.
- graph shrink guard: `kg/presence.json` label / edge counts of this run against the stored file.
  A held run leaves the stored presence file as it was. Q10 (KG-09) widens it to every graph
  write after the TBox gate.

A previous count of 0 or no previous value skips the rule (first load). `--allow_shrink "<reason>"`
lets a run through and the reason goes to the summary (and to docs/worklog.md by the person).
The baseline is carried forward: a held run keeps the baseline it compared with, so the next
run cannot pass just because the held run already shrank.

Python 3.9 syntax.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Optional

from rqa_common import lifecycle, s3keys
from rqa_common.errors import NotFoundError
from rqa_common.ports import ObjectStore, Registry, Sql

KB_COUNT_SQL = (
    "SELECT source, count(*) AS n FROM meta.clause WHERE doc_status = ANY(:statuses::text[])"
    " GROUP BY source ORDER BY source"
)
LIVE_STATUSES = ("final", "draft")
REASON_KB = "kb_count"
REASON_GRAPH = "graph_shrink"


@dataclass(frozen=True)
class ShrinkRule:
    ratio: float = 0.1
    floor_rows: int = 5

    def limit(self, previous: int) -> float:
        """The largest drop that still passes: max(ratio x previous, floor)."""
        return max(self.ratio * previous, float(self.floor_rows))


def shrunk(
    previous: Mapping[str, int], current: Mapping[str, int], rule: ShrinkRule
) -> list[dict[str, Any]]:
    """Keys whose count fell by more than the rule allows, sorted by key.

    A key missing from `current` counts as 0; a key with no or a zero previous count is skipped.
    """
    out = []
    for key in sorted(previous):
        prev = int(previous[key] or 0)
        if prev <= 0:
            continue
        cur = int(current.get(key, 0) or 0)
        drop = prev - cur
        if drop > rule.limit(prev):
            out.append(
                {
                    "key": key,
                    "previous": prev,
                    "current": cur,
                    "limit": math.floor(rule.limit(prev)),
                }
            )
    return out


def kb_counts(sql: Sql) -> dict[str, int]:
    """Live meta.clause rows per source (the KB count of the gate)."""
    statuses = [s for s in LIVE_STATUSES if lifecycle.is_loadable(s)]
    rows = sql.query(KB_COUNT_SQL, {"statuses": statuses})
    return {str(r["source"]): int(r["n"]) for r in rows}


def previous_summary(
    store: ObjectStore, registry: Registry, run_id: str
) -> Optional[dict[str, Any]]:
    """summary.json of the run in registry `RUN`/`LATEST_INGEST` (None: first run, same run or
    no file)."""
    latest = registry.get("RUN", "LATEST_INGEST") or {}
    prev = str(latest.get("run_id") or "")
    if not prev or prev == run_id:
        return None
    try:
        raw = store.get(s3keys.staging_prefix("load", prev) + "summary.json")
    except NotFoundError:
        return None
    data = json.loads(raw.decode("utf-8"))
    return data if isinstance(data, dict) else None


def kb_baseline(prev_summary: Optional[Mapping[str, Any]]) -> Optional[dict[str, int]]:
    """The counts a run compares with: `gate.kb.baseline_next` of the previous summary."""
    gate = (prev_summary or {}).get("gate") or {}
    base = (gate.get("kb") or {}).get("baseline_next")
    if not isinstance(base, dict):
        return None
    return {str(k): int(v) for k, v in base.items()}


def empty_gate(allow_shrink: str = "") -> dict[str, Any]:
    return {
        "held": False,
        "reasons": [],
        "allow_shrink": allow_shrink or None,
        "kb": None,
        "graph": None,
    }


def _hold(gate: dict[str, Any], reason: str, found: Sequence[Mapping[str, Any]]) -> bool:
    """Mark the gate held unless the run is allowed to shrink; True when it holds."""
    if not found:
        return False
    if gate.get("allow_shrink"):
        gate.setdefault("released", []).append(reason)
        return False
    gate["held"] = True
    if reason not in gate["reasons"]:
        gate["reasons"].append(reason)
    return True


def kb_gate(
    gate: dict[str, Any],
    counts: Mapping[str, int],
    baseline: Optional[Mapping[str, int]],
    rule: ShrinkRule,
) -> dict[str, Any]:
    """The KB count gate into `gate["kb"]` (in place); returns the gate."""
    found = shrunk(baseline or {}, counts, rule)
    held = _hold(gate, REASON_KB, found)
    gate["kb"] = {
        "counts": dict(sorted(counts.items())),
        "baseline": dict(sorted(baseline.items())) if baseline is not None else None,
        "shrunk": found,
        # the next run compares with the baseline again while this one is held
        "baseline_next": dict(sorted((baseline if held and baseline else counts).items())),
    }
    return gate


def presence_counts(presence: Optional[Mapping[str, Any]]) -> dict[str, int]:
    """`{"node:Clause": n, "edge:SUPERSEDES": n, ...}` of a kg/presence.json body."""
    out: dict[str, int] = {}
    for part, prefix in (("nodes", "node:"), ("edges", "edge:")):
        for label, n in ((presence or {}).get(part) or {}).items():
            out[prefix + str(label)] = int(n)
    return out


def stored_presence(store: ObjectStore) -> Optional[dict[str, Any]]:
    try:
        data = json.loads(store.get(s3keys.PRESENCE_KEY).decode("utf-8"))
    except NotFoundError:
        return None
    return data if isinstance(data, dict) else None


def graph_gate(
    gate: dict[str, Any],
    previous: Optional[Mapping[str, Any]],
    current: Mapping[str, Any],
    rule: ShrinkRule,
) -> bool:
    """The graph shrink guard into `gate["graph"]`; True = write the new presence file."""
    found = shrunk(presence_counts(previous), presence_counts(current), rule)
    held = _hold(gate, REASON_GRAPH, found)
    gate["graph"] = {"shrunk": found, "previous_run_id": (previous or {}).get("run_id")}
    return not held

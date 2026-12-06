"""`review` node: put a review queue item after the final answer (09-retrieval-agent.md 9.1,
04-data-model.md 4.2 · 4.3 · 7.5, D-053, Q12).

Code only, no LLM, no `stage` event (stage keeps 5 values). Runs after `final` is sent; a failure
is logged and never changes the answer.

- `kind = revision`: `question_type = revision_history` and a cited clause came through a
  revision step with `edge_confidence` below `agent.edge_low_confidence` (0.8).
- `kind = impact`: `question_type = impact` and a `compare_versions` result with
  `change_class = substantive` (Q13 adds that tool; until then this branch finds nothing).

Written with the logwriter account (INSERT on `review.item` only, migration 0060).
`id = sha256(kind|target_key|run_id)[:16]` with `target_key = query_id` and
`run_id = qa-{KST date}`, so the same `(kind, target, reason)` is `ON CONFLICT DO NOTHING`.
The conflict target is left out on purpose: naming `(id)` needs SELECT, which the logwriter does
not have (checked on PostgreSQL, tests/unit/agent/test_review_pg.py).
"""

from __future__ import annotations

import hashlib
from typing import Any

from agent.state import RequestState
from rqa_common.logging import get_logger
from rqa_common.ports import Sql

INSERT_SQL = (
    "INSERT INTO review.item (id, kind, doc_id, version_id, clause_ver_id, reason, evidence,"
    " run_id, source_url, confidence, impact, payload) VALUES (:id, :kind, :doc_id,"
    " :version_id, :clause_ver_id, :reason, :evidence, :run_id, :source_url, :confidence,"
    " :impact, :payload) ON CONFLICT DO NOTHING"
)
REASON_REVISION = "edge_low_confidence"
REASON_IMPACT = "substantive_change"
_log = get_logger("agent.review")


def item_id(kind: str, target_key: str, run_id: str) -> str:
    return hashlib.sha256("|".join([kind, target_key, run_id]).encode("utf-8")).hexdigest()[:16]


def _cited(state: RequestState) -> list[dict[str, Any]]:
    return list((state.final or {}).get("citations") or [])


def _row(
    state: RequestState,
    kind: str,
    reason: str,
    cite: dict[str, Any],
    confidence: float | None,
    payload: dict[str, Any],
    impact: str | None = None,
) -> dict[str, Any]:
    run_id = "qa-" + state.today
    record = state.evidence_cache.get(str(cite.get("clause_ver_id"))) or {}
    return {
        "id": item_id(kind, state.request.query_id, run_id),
        "kind": kind,
        "doc_id": record.get("doc_id"),
        "version_id": cite.get("version_id") or record.get("version_id"),
        "clause_ver_id": cite.get("clause_ver_id"),
        "reason": reason,
        "evidence": str(cite.get("quote") or "")[:200] or None,
        "run_id": run_id,
        "source_url": cite.get("source_url") or record.get("source_url"),
        "confidence": confidence,
        "impact": impact,
        "payload": {
            "target": state.request.query_id,
            "question_type": state.question_type,
            **payload,
        },
    }


def items(state: RequestState) -> list[dict[str, Any]]:
    """review.item rows for this request (at most one per kind)."""
    final = state.final or {}
    if final.get("cannot_answer") or final.get("type") != "final":
        return []
    rows: list[dict[str, Any]] = []
    low = state.budget.limits.edge_low_confidence
    if state.question_type == "revision_history":
        conf = {str(s.get("clause_ver_id")): s.get("edge_confidence") for s in state.revision_steps}
        for cite in _cited(state):
            value = conf.get(str(cite.get("clause_ver_id")))
            if value is not None and float(value) < low:
                rows.append(
                    _row(state, "revision", REASON_REVISION, cite, float(value), {"threshold": low})
                )
                break
    if state.question_type == "impact":
        changed = [c for c in state.compare_results if c.get("change_class") == "substantive"]
        cites = _cited(state)
        if changed and cites:
            rows.append(
                _row(
                    state,
                    "impact",
                    REASON_IMPACT,
                    cites[0],
                    None,
                    {"changes": len(changed)},
                    impact="high",
                )
            )
    return rows


def write(sql: Sql | None, state: RequestState) -> list[str]:
    """Insert the rows; returns their ids. Never raises (the answer is already sent)."""
    rows = items(state)
    if sql is None or not rows:
        return []
    done: list[str] = []
    for row in rows:
        try:
            sql.execute(INSERT_SQL, row)
            done.append(row["id"])
        except Exception as e:  # logged, never changes the answer (9.1)
            _log.event(
                "review_write_failed", level="WARN", kind=row["kind"], error_type=type(e).__name__
            )
    if done:
        _log.event("review_items", review_ids=done)
    return done

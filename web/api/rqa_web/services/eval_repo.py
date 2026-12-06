"""Evaluation dashboard reads (11-web.md 9 #6 · 10, 12-eval.md, WB-13, D-169).

`app.eval_run` / `app.eval_item` as written by `eval.store` (Q08 P08 · Q16 · Q17), read with
`rqa/aurora-app`. The web does not compute metrics: it shows what the stored run carries —
`summary.metrics`, `summary.by_type`, `summary.gate_keys` (the Q17 gate inputs of the Q16 report),
`summary.status`, `delta` — and the per-item `scores`, `passed`, `actual.trace` of the items.
This screen is not the CloudWatch dashboard of Q18.

- `runs(sql, kind, page)`: `GET /api/eval/runs?kind=` newest first.
- `run_detail(sql, run_id, failed_only, page)`: `GET /api/eval/runs/{run_id}` — the run and its
  items (`q_id` order; `?failed=true` keeps `passed = false`).
- `compare(sql, a, b)`: `GET /api/eval/compare?a=&b=` — per `q_id`: both `passed` and the score
  keys that differ; counts of fixed / broken / same.
"""

from __future__ import annotations

from typing import Any

from rqa_common import ids
from rqa_common.errors import InvalidError, NotFoundError
from rqa_web.paging import Page
from rqa_web.services.values import json_object, json_value

RUNS_SQL = """SELECT run_id, ts, git_sha, profile, models, prompt_ver, kind, parser_version, summary
FROM app.eval_run
WHERE (:kind = '' OR kind = :kind)
ORDER BY ts DESC, run_id DESC
LIMIT :n OFFSET :o"""
RUN_SQL = """SELECT run_id, ts, git_sha, profile, models, prompt_ver, kind, parser_version, summary
FROM app.eval_run WHERE run_id = :run_id"""
ITEMS_SQL = (
    "SELECT q_id, q_type, expected, actual, scores, router_ok, all_agencies_cited, passed\n"
    "FROM app.eval_item WHERE run_id = :run_id AND (:failed = false OR passed = false)\n"
    "ORDER BY q_id\nLIMIT :n OFFSET :o"
)
ALL_ITEMS_SQL = (
    "SELECT q_id, q_type, scores, passed FROM app.eval_item WHERE run_id = :run_id ORDER BY q_id"
)
SUMMARY_KEYS = ("metrics", "by_type", "gate_keys", "status", "split", "lang", "fake", "delta")


def check_run_id(run_id: str | None, field: str) -> str:
    if not run_id or not ids.EVAL_RUN_ID_RE.match(run_id):
        raise InvalidError(field + " is not an eval run_id", hint=field)
    return run_id


def check_kind(kind: str | None) -> str:
    if kind and kind not in ids.EVAL_KINDS:
        raise InvalidError("kind is qa, dates or parse", hint="kind")
    return kind or ""


def _run(row: dict[str, Any]) -> dict[str, Any]:
    summary = json_object(row.get("summary"))
    out: dict[str, Any] = {
        "run_id": str(row["run_id"]),
        "ts": row.get("ts"),
        "kind": row.get("kind"),
        "git_sha": row.get("git_sha"),
        "profile": row.get("profile"),
        "models": json_value(row.get("models")),
        "prompt_ver": json_value(row.get("prompt_ver")),
        "parser_version": row.get("parser_version"),
    }
    for key in SUMMARY_KEYS:
        out[key] = summary.get(key)
    out["cost"] = summary.get("cost")  # not written by eval.store yet: shown when present
    return out


def _item(row: dict[str, Any]) -> dict[str, Any]:
    actual = json_object(row.get("actual"))
    return {
        "q_id": str(row["q_id"]),
        "q_type": row.get("q_type"),
        "passed": row.get("passed"),
        "router_ok": row.get("router_ok"),
        "all_agencies_cited": row.get("all_agencies_cited"),
        "scores": json_object(row.get("scores")),
        "expected": json_value(row.get("expected")),
        "actual": actual,
        "trace": actual.get("trace"),
        "trace_id": actual.get("trace_id"),
    }


def runs(sql: Any, kind: str | None, page: Page) -> dict[str, Any]:
    rows = sql.query(RUNS_SQL, {"kind": check_kind(kind), "n": page.fetch, "o": page.offset})
    return page.result([_run(r) for r in rows])


def _one_run(sql: Any, run_id: str) -> dict[str, Any]:
    rows = sql.query(RUN_SQL, {"run_id": run_id})
    if not rows:
        raise NotFoundError("no such eval run")
    return _run(rows[0])


def run_detail(sql: Any, run_id: str, failed_only: bool, page: Page) -> dict[str, Any]:
    run = _one_run(sql, check_run_id(run_id, "run_id"))
    rows = sql.query(
        ITEMS_SQL, {"run_id": run_id, "failed": failed_only, "n": page.fetch, "o": page.offset}
    )
    return {"run": run, **page.result([_item(r) for r in rows])}


def _changed_scores(a: dict[str, Any], b: dict[str, Any]) -> dict[str, list[Any]]:
    return {k: [a.get(k), b.get(k)] for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)}


def compare(sql: Any, a: str | None, b: str | None) -> dict[str, Any]:
    run_a, run_b = _one_run(sql, check_run_id(a, "a")), _one_run(sql, check_run_id(b, "b"))
    left = {str(r["q_id"]): r for r in sql.query(ALL_ITEMS_SQL, {"run_id": run_a["run_id"]})}
    right = {str(r["q_id"]): r for r in sql.query(ALL_ITEMS_SQL, {"run_id": run_b["run_id"]})}
    counts = {"fixed": 0, "broken": 0, "same": 0, "only_a": 0, "only_b": 0}
    items = []
    for q_id in sorted(set(left) | set(right)):
        x, y = left.get(q_id), right.get(q_id)
        if x is None or y is None:
            counts["only_b" if x is None else "only_a"] += 1
            change = "only_b" if x is None else "only_a"
        elif bool(x.get("passed")) == bool(y.get("passed")):
            counts["same"] += 1
            change = "same"
        else:
            change = "fixed" if y.get("passed") else "broken"
            counts[change] += 1
        sx = json_object(x.get("scores")) if x else {}
        sy = json_object(y.get("scores")) if y else {}
        items.append(
            {
                "q_id": q_id,
                "q_type": (y or x or {}).get("q_type"),
                "a_passed": x.get("passed") if x else None,
                "b_passed": y.get("passed") if y else None,
                "change": change,
                "scores": _changed_scores(sx, sy),
            }
        )
    return {"a": run_a, "b": run_b, "counts": counts, "items": items}

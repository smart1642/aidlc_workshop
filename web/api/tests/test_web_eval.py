"""WB-13 (11-web.md 9 #6 · 14, D-169): eval runs, one run with items, comparison; user+ reads
what eval.store wrote (summary.metrics / by_type / gate_keys) without computing metrics."""

from __future__ import annotations

import json
from typing import Any

import pytest
from web_helpers import Env, RecordingSql

from rqa_web.services.eval_repo import ALL_ITEMS_SQL, ITEMS_SQL, RUN_SQL, RUNS_SQL

A = "eval-qa-20261205T010000Z-abc1234"
B = "eval-qa-20261206T010000Z-def5678"
SUMMARY = {
    "metrics": {"r5_strict": 0.8},
    "by_type": {"single": {"n": 3}},
    "gate_keys": {"gold_cited_rate": 0.7, "promptfoo_fail": 0},
    "status": "ok",
    "split": "all",
}
RUNS = {
    A: {"run_id": A, "ts": "2026-12-05 01:00:00", "git_sha": "abc1234", "profile": "aws",
        "models": json.dumps({"compose": "m"}), "prompt_ver": json.dumps({"compose": "compose@2"}),
        "kind": "qa", "parser_version": None, "summary": json.dumps(SUMMARY)},
    B: {"run_id": B, "ts": "2026-12-06 01:00:00", "git_sha": "def5678", "profile": "aws",
        "models": {"compose": "m"}, "prompt_ver": "compose@2", "kind": "qa",
        "parser_version": None, "summary": None},
}  # fmt: skip
ITEMS = {
    A: [
        {"q_id": "G01", "q_type": "single", "passed": False, "scores": json.dumps({"r5": 0}),
         "actual": json.dumps({"trace": {"tools": ["search_clauses"]}, "trace_id": "1-abc"})},
        {"q_id": "G02", "q_type": "single", "passed": True, "scores": {"r5": 1}, "actual": None},
        {"q_id": "G03", "q_type": "multi", "passed": True, "scores": {"r5": 1}, "actual": None},
    ],
    B: [
        {"q_id": "G01", "q_type": "single", "passed": True, "scores": {"r5": 1}, "actual": None},
        {"q_id": "G02", "q_type": "single", "passed": False, "scores": {"r5": 0}, "actual": None},
        {"q_id": "G04", "q_type": "multi", "passed": True, "scores": {"r5": 1}, "actual": None},
    ],
}  # fmt: skip


def answer(sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    if sql == RUNS_SQL:
        rows = sorted(RUNS.values(), key=lambda r: str(r["ts"]), reverse=True)
        rows = [r for r in rows if not params["kind"] or r["kind"] == params["kind"]]
        return rows[params["o"] : params["o"] + params["n"]]
    if sql == RUN_SQL:
        return [RUNS[params["run_id"]]] if params["run_id"] in RUNS else []
    if sql == ITEMS_SQL:
        rows = [r for r in ITEMS[params["run_id"]] if not params["failed"] or not r["passed"]]
        return rows[params["o"] : params["o"] + params["n"]]
    if sql == ALL_ITEMS_SQL:
        return ITEMS[params["run_id"]]
    raise AssertionError(sql)


def _client() -> Any:
    return Env(sql=RecordingSql(answer)).client()


def test_runs_list_shows_the_stored_summary() -> None:
    body = _client().get("/api/eval/runs").json()
    assert [r["run_id"] for r in body["items"]] == [B, A]
    a = body["items"][1]
    assert a["gate_keys"] == SUMMARY["gate_keys"]
    assert a["metrics"] == {"r5_strict": 0.8}
    assert a["by_type"] == {"single": {"n": 3}}
    assert a["prompt_ver"] == {"compose": "compose@2"}
    assert body["items"][0]["metrics"] is None  # a run without summary still lists
    assert body["items"][0]["prompt_ver"] == "compose@2"
    page = _client().get("/api/eval/runs", params={"limit": 1, "kind": "qa"}).json()
    assert page["next_cursor"]


def test_one_run_with_failed_items_and_trace() -> None:
    body = _client().get("/api/eval/runs/" + A, params={"failed": "true"}).json()
    assert body["run"]["run_id"] == A
    assert [i["q_id"] for i in body["items"]] == ["G01"]
    first = body["items"][0]
    assert first["trace"] == {"tools": ["search_clauses"]}
    assert first["trace_id"] == "1-abc"
    assert first["scores"] == {"r5": 0}
    every = _client().get("/api/eval/runs/" + A).json()["items"]
    assert len(every) == 3


def test_compare_counts_fixed_broken_and_only() -> None:
    body = _client().get("/api/eval/compare", params={"a": A, "b": B}).json()
    assert body["counts"] == {"fixed": 1, "broken": 1, "same": 0, "only_a": 1, "only_b": 1}
    by_id = {i["q_id"]: i for i in body["items"]}
    assert by_id["G01"]["change"] == "fixed"
    assert by_id["G01"]["scores"] == {"r5": [0, 1]}
    assert by_id["G03"]["b_passed"] is None
    assert by_id["G04"]["change"] == "only_b"


@pytest.mark.parametrize(
    ("path", "params", "status", "detail"),
    [
        ("/api/eval/runs/nope", {}, 400, "run_id"),
        ("/api/eval/runs/eval-qa-20200101T000000Z-0000000", {}, 404, None),
        ("/api/eval/runs", {"kind": "chat"}, 400, "kind"),
        ("/api/eval/compare", {"a": A}, 400, "b"),
        ("/api/eval/compare", {"a": "x", "b": B}, 400, "a"),
        ("/api/eval/compare", {"a": A, "b": "eval-qa-20200101T000000Z-0000000"}, 404, None),
    ],
)
def test_errors(path: str, params: dict[str, str], status: int, detail: str | None) -> None:
    r = _client().get(path, params=params)
    assert r.status_code == status
    assert r.json()["error"].get("detail") == detail


def test_login_needed() -> None:
    assert Env().anonymous().get("/api/eval/runs").status_code == 401

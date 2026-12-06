"""WB-12 (11-web.md 9 #4 · 14, D-078 · D-169): review list and decisions, reviewer+ only,
decisions are INSERTs into review.decision and nothing else."""

from __future__ import annotations

from typing import Any

import pytest
from web_helpers import Env, RecordingSql

from rqa_web.services.reviews import EXISTS_SQL, INSERT_SQL, LIST_SQL

ITEM = {
    "id": "rv-0123456789abcdef01234567",
    "kind": "same_label_changed",
    "doc_id": "FDA-Q7",
    "version_id": None,
    "clause_ver_id": None,
    "reason": "same_label_held",
    "evidence": None,
    "run_id": "collect-2026-12-06",
    "source_url": "https://www.fda.gov/x",
    "confidence": None,
    "impact": None,
    "payload": {"file_sha": "a" * 64},
    "created_at": "2026-12-06T01:00:00Z",
    "decision": None,
    "memo": None,
    "pr_url": None,
    "decided_at": None,
    "n_decisions": 1,
}
UNKNOWN = {**ITEM, "id": "rv-x", "kind": "future_kind", "decision": "reject", "memo": "틀림"}


def answer(sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    if sql == LIST_SQL:
        rows = [r for r in (ITEM, UNKNOWN) if not params["kind"] or r["kind"] == params["kind"]]
        return rows[params["o"] : params["o"] + params["n"]]
    if sql == EXISTS_SQL:
        return [{"one": 1}] if params["id"] in (ITEM["id"], UNKNOWN["id"]) else []
    raise AssertionError(sql)


def _env() -> tuple[Env, RecordingSql]:
    sql = RecordingSql(answer)
    return Env(sql=sql), sql


@pytest.mark.parametrize("groups", [("reviewer",), ("dev",), ("admin",)])
def test_reviewer_and_up_see_the_queue(groups: tuple[str, ...]) -> None:
    env, _ = _env()
    body = env.client(groups=groups).get("/api/reviews").json()
    first = body["items"][0]
    assert first["target"] == {"doc_id": "FDA-Q7", "version_id": None, "clause_ver_id": None}
    assert first["state"] == "open"
    assert first["decision"] is None
    other = body["items"][1]
    assert other["kind"] == "future_kind"  # unknown kinds are listed (D-074)
    assert other["state"] == "closed"
    assert other["decision"]["memo"] == "틀림"


def test_user_gets_403_and_anonymous_401() -> None:
    env, sql = _env()
    r = env.client(groups=("user",)).get("/api/reviews")
    assert (r.status_code, r.json()["error"]["detail"]) == (403, "role")
    r = env.client(groups=("user",)).post(
        "/api/reviews/" + ITEM["id"] + "/decision", json={"decision": "approve"}
    )
    assert r.status_code == 403
    assert env.anonymous().get("/api/reviews").status_code == 401
    assert sql.writes == []


def test_rqa_role_claim_wins_over_groups_on_the_api() -> None:
    env, _ = _env()
    token = env.token("u-9", ("user",), extra={"rqa_role": "reviewer"})
    assert env.anonymous().get("/api/reviews", headers={"X-Auth-Token": token}).status_code == 200


def test_filters_and_paging() -> None:
    env, sql = _env()
    c = env.client(groups=("reviewer",))
    page = c.get("/api/reviews", params={"limit": 1, "state": "all"}).json()
    assert [i["id"] for i in page["items"]] == [ITEM["id"]]
    assert page["next_cursor"]
    kinds = c.get("/api/reviews", params={"kind": "future_kind"}).json()["items"]
    assert [i["kind"] for i in kinds] == ["future_kind"]
    assert sql.queries[-1][1]["state"] == "open"
    for params, field in [({"kind": "Bad Kind"}, "kind"), ({"state": "done"}, "state")]:
        r = c.get("/api/reviews", params=params)
        assert (r.status_code, r.json()["error"]["detail"]) == (400, field)


def test_decision_is_one_insert_with_the_token_sub() -> None:
    env, sql = _env()
    c = env.client(sub="rev-1", groups=("reviewer",))
    r = c.post(
        "/api/reviews/" + ITEM["id"] + "/decision",
        json={"decision": "reject", "memo": " 틀림 ", "user_sub": "someone-else", "extra": 1},
    )
    assert r.json() == {
        "recorded": True,
        "item_id": ITEM["id"],
        "decision": "reject",
        "closes": True,
    }
    assert sql.writes == [
        (
            INSERT_SQL,
            {
                "item_id": ITEM["id"],
                "decision": "reject",
                "memo": "틀림",
                "pr_url": None,
                "user_sub": "rev-1",
            },
        )
    ]
    memo = c.post(
        "/api/reviews/" + ITEM["id"] + "/decision", json={"decision": "memo", "memo": "a"}
    )
    assert memo.json()["closes"] is False
    pr = "https://github.com/example/repo/pull/7"
    ok = c.post(
        "/api/reviews/" + ITEM["id"] + "/decision", json={"decision": "approve", "pr_url": pr}
    )
    assert ok.status_code == 200
    assert sql.writes[-1][1]["pr_url"] == pr


@pytest.mark.parametrize(
    ("item", "body", "status", "detail"),
    [
        ("rv-missing", {"decision": "approve"}, 404, None),
        ("bad id!", {"decision": "approve"}, 400, "id"),
        ("rv-x", {"decision": "delete"}, 400, "decision"),
        ("rv-x", {"decision": "memo", "memo": "x" * 2001}, 400, "memo"),
        ("rv-x", {"decision": "approve", "pr_url": "https://example.org/pr/1"}, 400, "pr_url"),
        ("rv-x", {"decision": "approve", "pr_url": "https://github.com/a b"}, 400, "pr_url"),
        ("rv-x", {}, 400, "decision"),
    ],
)
def test_decision_errors_write_nothing(
    item: str, body: dict[str, Any], status: int, detail: str | None
) -> None:
    env, sql = _env()
    r = env.client(groups=("reviewer",)).post("/api/reviews/" + item + "/decision", json=body)
    assert r.status_code == status
    assert r.json()["error"].get("detail") == detail
    assert sql.writes == []

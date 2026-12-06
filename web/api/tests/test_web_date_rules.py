"""Q19 pattern approval (11-web.md 9.1 · 10 · 14, WB-14, D-090 · D-172): the date_rules view,
the decision as one INSERT, and the patch text (input rules -> expected diff). The web never
writes Git and never flips `approved` by itself."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import test_web_collect_rows as COL
import yaml
from web_helpers import REPO_ROOT, Env, GsiRegistry, RecordingSql

from rqa_common.errors import InvalidError, NotFoundError
from rqa_web.services.date_rules import (
    INSERT_SQL,
    approval_patch,
    date_rules_view,
    extraction,
    pr_body,
    rule_hash,
)

SOURCES = (REPO_ROOT / "config" / "sources.yaml").read_text(encoding="utf-8")
CFG = yaml.safe_load(SOURCES)
RULES = {str(s["source"]): s["date_rules"] for s in CFG["sources"] if "date_rules" in s}

SMALL = """schema_version: "1.2"
sources:
  - source: AAA
    name: A
    date_rules:
      approved: false
      approved_by: null
      fields:
        - {name: effective_date, where: text, regex: 'x(?P<date>.+)', basis: text}
    parse: {approved: false}

  - {source: BBB, name: B, date_rules: {approved: false, fields: []}}
  - source: CCC
    date_rules: {approved: true, fields: []}
"""

SMALL_AAA = """rqa pattern approval: AAA date_rules approved: false -> true
base RQA_GIT_SHA: abc1234

--- a/config/sources.yaml
+++ b/config/sources.yaml
@@ -3,7 +3,7 @@
   - source: AAA
     name: A
     date_rules:
-      approved: false
+      approved: true
       approved_by: null
       fields:
         - {name: effective_date, where: text, regex: 'x(?P<date>.+)', basis: text}
"""


def _apply(text: str, patch: str) -> str:
    """Apply the one-hunk diff of approval_patch to `text` at the hunk's line number."""
    lines = text.splitlines(keepends=True)
    body = patch.splitlines(keepends=True)
    at = next(i for i, line in enumerate(body) if line.startswith("@@"))
    line_no = int(re.match(r"@@ -(\d+)", body[at]).group(1)) - 1  # type: ignore[union-attr]
    out = lines[:line_no]
    for line in body[at + 1 :]:
        if line.startswith(" "):
            assert lines[line_no] == line[1:]
            out.append(line[1:])
            line_no += 1
        elif line.startswith("-"):
            assert lines[line_no] == line[1:]
            line_no += 1
        elif line.startswith("+"):
            out.append(line[1:])
    return "".join(out + lines[line_no:])


def test_rule_hash_is_key_order_free_and_16_hex() -> None:
    a = rule_hash({"approved": False, "fields": [{"name": "x", "where": "text"}]})
    b = rule_hash({"fields": [{"where": "text", "name": "x"}], "approved": False})
    assert a == b
    assert len(a) == 16
    assert int(a, 16) >= 0
    assert rule_hash({"approved": True, "fields": []}) != rule_hash(
        {"approved": False, "fields": []}
    )


def test_patch_of_a_block_entry_is_the_expected_diff() -> None:
    assert approval_patch(SMALL, "AAA", "abc1234") == SMALL_AAA


def test_patch_of_a_flow_entry_changes_only_that_line() -> None:
    patch = approval_patch(SMALL, "BBB", "abc1234")
    assert "-  - {source: BBB, name: B, date_rules: {approved: false, fields: []}}" in patch
    assert "+  - {source: BBB, name: B, date_rules: {approved: true, fields: []}}" in patch
    after = yaml.safe_load(_apply(SMALL, patch))
    approved = {s["source"]: s["date_rules"]["approved"] for s in after["sources"]}
    assert approved == {"AAA": False, "BBB": True, "CCC": True}
    assert after["sources"][0]["parse"] == {"approved": False}  # outside date_rules


@pytest.mark.parametrize(("source", "error"), [("CCC", InvalidError), ("ZZZ", NotFoundError)])
def test_patch_refuses_approved_or_unknown_sources(source: str, error: type[Exception]) -> None:
    with pytest.raises(error):
        approval_patch(SMALL, source, "abc1234")


@pytest.mark.parametrize("source", sorted(RULES))
def test_patch_on_the_real_sources_file_flips_one_source(source: str) -> None:
    patch = approval_patch(SOURCES, source, "abc1234")
    after = yaml.safe_load(_apply(SOURCES, patch))
    for entry in after["sources"]:
        if "date_rules" in entry:
            assert entry["date_rules"]["approved"] is (entry["source"] == source)
    assert CFG["sources"] != after["sources"]


def test_extraction_counts_dated_rows_and_keeps_three_samples() -> None:
    rows = [
        {"site_code": "S1", "effective_date": "2024-08-01", "date_basis": "text"},
        {"site_code": "S2", "effective_date": ""},
        {"site_code": "S3", "revised_date": "2023-01-01"},
        {"site_code": "S4"},
    ]
    out = extraction(rows)
    assert (out["n_rows"], out["n_dated"], out["rate"]) == (4, 2, 0.5)
    assert [s["site_code"] for s in out["samples"]] == ["S1", "S2", "S3"]
    assert out["samples"][1]["effective_date"] == ""
    assert extraction([]) == {"n_rows": 0, "n_dated": 0, "rate": None, "samples": []}


def test_view_lists_drafts_with_rate_from_the_latest_run() -> None:
    body = (
        Env(registry=COL._registry())
        .client(groups=("reviewer",))
        .get("/api/admin/sources/date-rules")
    )
    assert body.status_code == 200
    data = body.json()
    assert data["run_id"] == "collect-2026-12-06"
    by = {i["site_code"]: i for i in data["items"]}
    assert set(by) == set(RULES)
    assert by["MFDS"]["rule_hash"] == rule_hash(RULES["MFDS"])
    assert by["MFDS"]["approved"] is False
    assert by["MFDS"]["extraction"]["n_rows"] == 1
    assert by["MFDS"]["extraction"]["rate"] == 1.0
    assert by["FDA"]["extraction"]["n_dated"] == 0
    assert by["FDA"]["extraction"]["rate"] == 0.0
    assert len(by["FDA"]["extraction"]["samples"]) == 2


def test_view_without_a_run_has_no_rate() -> None:
    view = date_rules_view(GsiRegistry(), SMALL)
    assert view["run_id"] is None
    assert [i["site_code"] for i in view["items"]] == ["AAA", "BBB", "CCC"]
    assert view["items"][0]["extraction"]["rate"] is None


def _post(
    sql: RecordingSql, site: str, body: dict[str, Any], groups: tuple[str, ...] = ("reviewer",)
) -> Any:
    env = Env(registry=COL._registry(), sql=sql)
    return env.client(sub="rev-1", groups=groups).post(
        "/api/admin/sources/" + site + "/date-rules/decision", json=body
    )


def test_approve_records_one_row_and_returns_patch_and_pr_body() -> None:
    sql = RecordingSql()
    h = rule_hash(RULES["MFDS"])
    r = _post(sql, "MFDS", {"rule_hash": h, "decision": "approve", "memo": " 표본 확인 "})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["recorded"] is True
    assert out["patch"].startswith("rqa pattern approval: MFDS")
    assert "base RQA_GIT_SHA: abc1234" in out["patch"]
    assert "+      approved: true" in out["patch"]
    assert "추출률: 100.0% (1/1)" in out["pr_body"]
    assert "메모: 표본 확인" in out["pr_body"]
    assert sql.writes == [
        (
            INSERT_SQL,
            {
                "site_code": "MFDS",
                "rule_hash": h,
                "decision": "approve",
                "memo": "표본 확인",
                "pr_url": None,
                "user_sub": "rev-1",
            },
        )
    ]
    assert "UPDATE" not in INSERT_SQL
    assert "DELETE" not in INSERT_SQL


def test_reject_and_memo_record_without_patch() -> None:
    sql = RecordingSql()
    h = rule_hash(RULES["FDA"])
    body = {"rule_hash": h, "decision": "memo", "pr_url": "https://github.com/o/r/pull/3"}
    out = _post(sql, "FDA", body).json()
    assert (out["patch"], out["pr_body"]) == (None, None)
    assert sql.writes[0][1]["pr_url"] == "https://github.com/o/r/pull/3"


@pytest.mark.parametrize(
    ("site", "body", "status", "detail"),
    [
        ("MFDS", {"rule_hash": "0" * 16, "decision": "approve"}, 400, "rule_hash"),
        ("MFDS", {"rule_hash": "XYZ", "decision": "approve"}, 400, "rule_hash"),
        ("MFDS", {"rule_hash": "0" * 16, "decision": "delete"}, 400, "decision"),
        ("MFDS", {"rule_hash": "0" * 16, "decision": "memo", "pr_url": "http://x"}, 400, "pr_url"),
        ("NOPE", {"rule_hash": "0" * 16, "decision": "approve"}, 404, None),
        ("bad code", {"rule_hash": "0" * 16, "decision": "approve"}, 404, None),
        ("OTH-AU", {"rule_hash": "0" * 16, "decision": "approve"}, 404, None),
    ],
)
def test_bad_decisions_write_nothing(
    site: str, body: dict[str, Any], status: int, detail: str | None
) -> None:
    sql = RecordingSql()
    r = _post(sql, site, body)
    assert r.status_code == status, r.text
    if detail:
        assert r.json()["error"]["detail"] == detail
    assert sql.writes == []


def test_roles_user_403_reviewer_and_admin_ok() -> None:
    env = Env(registry=COL._registry())
    assert env.client(groups=("user",)).get("/api/admin/sources/date-rules").status_code == 403
    for groups in (("reviewer",), ("dev",), ("admin",)):
        assert env.client(groups=groups).get("/api/admin/sources/date-rules").status_code == 200
    r = _post(RecordingSql(), "MFDS", {"rule_hash": "0" * 16, "decision": "approve"}, ("user",))
    assert r.status_code == 403


def test_pr_body_escapes_cells_and_handles_no_rows() -> None:
    view = {
        "site_code": "AAA",
        "name": None,
        "rule_hash": "0" * 16,
        "run_id": None,
        "extraction": extraction([{"site_code": "S|1", "date_snippet": "a\nb"}]),
    }
    text = pr_body(view, "sha", None)
    assert "S\\|1" in text
    assert "a b" in text
    assert "메모: -" in text
    empty = pr_body({**view, "extraction": extraction([])}, "sha", "m")
    assert "추출률: 없음" in empty
    assert "| - | - |" in empty


def test_sources_file_fixture_is_the_bundle() -> None:
    assert Path(REPO_ROOT / "config" / "sources.yaml").is_file()

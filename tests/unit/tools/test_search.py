"""tools/search/impl.py: search_clauses and get_clause on fake ports (09 3.3 unit test list)."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from rqa_common.adapters.fake import FakeSql, FakeVectorSearch
from rqa_common.errors import ConfigError, InvalidError, NotFoundError
from tests.unit.tools.rows import KEY, TEXT_V1, clause_row, hit
from tools.common import ToolDeps
from tools.run import call_tool
from tools.search import impl
from tools.search.filters import doc_types_named, expand_agencies

pytest.importorskip("jsonschema")
TODAY = date(2026, 12, 6)
V1 = clause_row("2021-03-01", valid_from=20210301, valid_to=20240801, text=TEXT_V1)
V2 = clause_row("2024-08-01")


def _deps(sql: FakeSql, kb: FakeVectorSearch | None = None) -> ToolDeps:
    return ToolDeps(sql=sql, kb=kb or FakeVectorSearch(), today=lambda: TODAY)


def _sql(*clause_rows: dict[str, Any]) -> FakeSql:
    return (
        FakeSql()
        .on_query(r"label = 'Regulation' AND n.in_source\s+AND length", [])
        .on_query(r"lifecycle' = 'withdrawn'", [])
        .on_query(r"clause_ver_id = ANY\(:ids", list(clause_rows))
    )


def test_search_normal_path_forces_filters_and_fills_items() -> None:
    kb = FakeVectorSearch().script(
        None, [hit(V2["clause_ver_id"], 0.82), hit(V2["clause_ver_id"], 0.5, 2)]
    )
    sql = _sql(V2)
    out = impl.search_clauses(_deps(sql, kb), {"query": "중대한 일탈 보고"})
    assert out["not_confirmed"] is False
    item = out["items"][0]
    assert item["clause_ver_id"] == V2["clause_ver_id"]
    assert item["piece_nos"] == [1, 2]
    assert item["valid_to"] == "9999-12-31"  # D-055
    assert item["excerpt"].startswith("제조업자는")  # header line removed
    assert item["score"] == 0.82
    # forced filter: today, final only, no time-query filter without as_of
    conds = kb.calls[0].args["filters"]["all"]
    assert {"key": "valid_from", "op": "lte", "value": 20261206} in conds
    assert {"key": "doc_status", "op": "in", "value": ["final"]} in conds
    assert not any(c["key"] == "window_state" for c in conds)
    assert out["applied_filter"]["revalidated"] is True
    reval = next(c for c in sql.calls if "ANY(:ids" in c.args["sql"])
    assert "mc.valid_to > :as_of" in reval.args["sql"]
    assert reval.args["params"]["statuses"] == ["final"]


def test_search_time_query_agency_group_and_doc_type() -> None:
    kb = FakeVectorSearch().script(None, [])
    out = impl.search_clauses(
        _deps(_sql(), kb),
        {
            "query": "2021년 시행규칙의 보고 기준",
            "as_of": "2021-06-01",
            "include_draft": True,
            "filter": {"agency": ["MFDS"], "doc_type": ["regulation", "annex"]},
        },
    )
    conds = kb.calls[0].args["filters"]["all"]
    assert {"key": "version_basis", "op": "ne", "value": "collection"} in conds
    assert {"key": "window_state", "op": "in", "value": ["closed", "open"]} in conds
    assert {"key": "agency", "op": "in", "value": ["MFDS", "LAW"]} in conds
    assert {"key": "doc_type", "op": "in", "value": ["regulation"]} in conds
    assert {"key": "doc_status", "op": "in", "value": ["final", "draft"]} in conds
    applied = out["applied_filter"]
    assert applied["agency_expanded_from"] == ["MFDS"]
    assert applied["doc_type_dropped"] == ["annex"]
    assert (out["items"], out["not_confirmed"]) == ([], True)


def test_search_drops_rows_meta_clause_rejects_and_caps_per_doc() -> None:
    others = [clause_row(f"2024-0{i}-01", key=KEY + str(i)) for i in range(1, 6)]
    hits = [hit(r["clause_ver_id"], 0.9 - i * 0.1) for i, r in enumerate(others)]
    hits.append(hit("MFDS/X/stale@2020-01-01", 0.95))  # not in meta.clause any more
    kb = FakeVectorSearch().script(None, hits)
    out = impl.search_clauses(_deps(_sql(*others), kb), {"query": "q", "top_k": 10})
    ids = [i["clause_ver_id"] for i in out["items"]]
    assert "MFDS/X/stale@2020-01-01" not in ids
    assert len(ids) == 3  # search.per_doc_max
    # offset continues inside the ranked list; doc_id switches the per-document cap off
    out = impl.search_clauses(
        _deps(_sql(*others), kb), {"query": "q", "doc_id": "MFDS-GMP-REG", "offset": 3, "top_k": 10}
    )
    assert len(out["items"]) == 2


def test_search_code_channel_with_a_document_clue() -> None:
    v = dict(V2)
    sql = (
        FakeSql()
        .on_query(r"mc.number = :code", [v])
        .on_query(r"lifecycle' = 'withdrawn'", [])
        .on_query(r"clause_ver_id = ANY\(:ids", [])
    )
    kb = FakeVectorSearch().script(None, [])
    out = impl.search_clauses(_deps(sql, kb), {"query": "제12조의2 보고", "doc_id": "MFDS-GMP-REG"})
    assert out["items"][0]["score"] == 1.0
    assert out["applied_filter"]["codes"] == ["제12조의2"]
    code_call = next(c for c in sql.calls if ":code" in c.args["sql"])
    assert code_call.args["params"]["code"] == "제12조의2"


def test_search_notices_for_a_withdrawn_document() -> None:
    sql = (
        FakeSql()
        .on_query(
            r"lifecycle' = 'withdrawn'",
            [
                {
                    "doc_id": "MFDS-GMP-REG",
                    "lifecycle": "withdrawn",
                    "ended_at": "2025-01-01",
                    "replaced_by": "MFDS-NEW",
                    "valid_to": 20250101,
                },
                {
                    "doc_id": "MFDS-GMP-REG",
                    "lifecycle": "withdrawn",
                    "ended_at": "2027-01-01",
                    "replaced_by": None,
                    "valid_to": 20270101,
                },
            ],
        )
        .on_query(r"clause_ver_id = ANY\(:ids", [])
        .on_query(r"mc.number = :code", [])
    )
    out = impl.search_clauses(
        _deps(sql, FakeVectorSearch()), {"query": "보고", "doc_id": "MFDS-GMP-REG"}
    )
    assert out["notices"] == [
        {
            "doc_id": "MFDS-GMP-REG",
            "doc_status": "withdrawn",
            "valid_to": "2025-01-01",
            "replaced_by_doc_id": "MFDS-NEW",
            "reason": "replaced",
        }
    ]


@pytest.mark.parametrize(
    "args",
    [
        {"query": "q", "top_k": 11},
        {"query": "q", "kb": "compare"},
        {"query": "q", "offset": -1},
        {"query": "q", "as_of": "2024-02-30"},
        {"query": " "},
    ],
)
def test_search_invalid_arguments(args: dict[str, Any]) -> None:
    with pytest.raises(InvalidError):
        impl.search_clauses(_deps(_sql()), args)


def test_search_without_kb_is_config_error() -> None:
    with pytest.raises(ConfigError):
        impl.search_clauses(ToolDeps(sql=_sql(), kb=None), {"query": "q"})


def test_get_clause_paths() -> None:
    sql = FakeSql().on_query(r"clause_ver_id = :cvid", [V1])
    out = impl.get_clause(
        _deps(sql), {"clause_ver_id": V1["clause_ver_id"], "clause_key": "ignored"}
    )
    assert out["found"] is True
    assert out["clause"]["valid_to"] == "2024-08-01"  # old version by id
    assert "IN ('final', 'draft')" in sql.calls[0].args["sql"]
    assert "valid_to >" not in sql.calls[0].args["sql"]
    sql = FakeSql().on_query(
        r"clause_key = :key AND mc.doc_status = 'final'\s+AND mc.valid_from <= :as_of AND", [V2]
    )
    out = impl.get_clause(_deps(sql), {"clause_key": KEY, "offset": 5}, max_chars=10)
    assert out["clause"]["text"] == V2["text"][5:15]
    assert (out["truncated"], out["next_offset"]) == (True, 15)


def test_get_clause_version_not_found_and_not_found() -> None:
    sql = (
        FakeSql()
        .on_query(r"valid_to > :as_of", [])
        .on_query(
            r"ORDER BY mc.valid_from DESC, mc.version_id DESC\nLIMIT 1$",
            [
                {
                    "clause_ver_id": V1["clause_ver_id"],
                    "version_id": "2021-03-01",
                    "valid_from": 20210301,
                }
            ],
        )
    )
    out = impl.get_clause(_deps(sql), {"clause_key": KEY, "as_of": "2023-01-01"})
    assert (out["found"], out["not_confirmed"]) == (False, True)
    assert out["nearest_prior"] == {
        "clause_ver_id": V1["clause_ver_id"],
        "version_id": "2021-03-01",
        "valid_from": "2021-03-01",
    }
    empty = FakeSql().on_query(r"meta.clause", [])
    with pytest.raises(NotFoundError) as info:
        impl.get_clause(_deps(empty), {"clause_key": "MFDS/NONE/1"})
    assert info.value.hint == impl.NOT_FOUND_HINT
    with pytest.raises(NotFoundError):
        impl.get_clause(_deps(empty), {"clause_ver_id": "MFDS/NONE/1@2020-01-01"})
    with pytest.raises(InvalidError):
        impl.get_clause(_deps(empty), {})


def test_call_tool_envelopes() -> None:
    kb = FakeVectorSearch().script(None, [hit(V2["clause_ver_id"], 0.7)])
    env = call_tool("search_clauses", {"query": "보고", "unknown": 1}, _deps(_sql(V2), kb))
    assert env["status"] == "ok"
    assert env["result"]["items"]
    bad = call_tool("search_clauses", {"query": "q", "top_k": 50}, _deps(_sql()))
    assert bad["status"] == "error"
    assert bad["error"]["code"] == "INVALID"
    missing = call_tool("get_clause", {"clause_key": "x"}, _deps(FakeSql().on_query("meta", [])))
    assert missing["error"]["code"] == "NOT_FOUND"
    broken = call_tool("search_clauses", {"query": "q"}, _deps(FakeSql(), kb))  # SQL fails
    assert (broken["error"]["code"], broken["error"]["retryable"]) == ("UNAVAILABLE", True)
    sql = FakeSql().on_query(r"clause_key = :key", [clause_row(text="가" * 9000)])
    long = call_tool("get_clause", {"clause_key": KEY}, _deps(sql))
    assert long["result"]["truncated"] is True
    assert len(long["result"]["clause"]["text"]) < 8000
    unknown = call_tool("drop_table", {}, _deps(FakeSql()))
    assert unknown["error"]["code"] == "INVALID"


def test_filters_helpers() -> None:
    assert expand_agencies(["FDA", "EMA"]) == ["FDA", "EMA", "EC"]
    assert doc_types_named(["guidance"], "FDA guidance on data") == (["guidance"], [])
    assert impl.excerpt_of("[h]\n[머리] head\nbody", 3) == "bod"

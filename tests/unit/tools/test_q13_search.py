"""tools/search/versions.py on fake rows: get_revision_history · compare_versions · list_sources
(field shape against contracts/tool_outputs, 0 rows, INVALID). SQL itself: test_q13_pg.py."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from rqa_common.adapters.fake import FakeRegistry, FakeSql
from rqa_common.errors import InvalidError, UnavailableError
from tests.unit.helpers import REPO_ROOT, load_json
from tests.unit.tools.rows import DOC, KEY, TEXT_V1, TEXT_V2
from tools.common import ToolDeps
from tools.run import call_tool, check_limits
from tools.search import versions as V

jsonschema = pytest.importorskip("jsonschema")

TODAY = date(2026, 12, 6)


def _schema(name: str) -> Any:
    return load_json(REPO_ROOT / "contracts" / "tool_outputs" / (name + ".schema.json"))


def _valid(name: str, result: dict[str, Any]) -> None:
    jsonschema.validate(result, _schema(name))


def _ver(vid: str, vf: int, vt: int, state: str = "closed") -> dict[str, Any]:
    return {
        "version_id": vid,
        "version_label": vid + " 개정",
        "valid_from": vf,
        "valid_to": vt,
        "doc_status": "final",
        "version_basis": "effective",
        "window_state": state,
        "source": "MFDS",
    }


HISTORY = [
    _ver("2019-01-01", 20190101, 20210301),
    _ver("2021-03-01", 20210301, 20240801),
    _ver("2024-08-01", 20240801, 99991231, "open"),
]
COUNTS = [
    {"from_ver": "2019-01-01", "to_ver": "2021-03-01", "substantive": 1, "editorial": 2},
    {"from_ver": "2021-03-01", "to_ver": "2024-08-01", "substantive": 3, "editorial": 0},
    {"from_ver": "2021-03-01", "to_ver": "", "substantive": 1, "editorial": 0},  # deleted
]


def _deps(sql: FakeSql, registry: Any = None) -> ToolDeps:
    return ToolDeps(sql=sql, today=lambda: TODAY, registry=registry)


def _history_sql() -> FakeSql:
    return (
        FakeSql()
        .on_query("label = 'RegulationVersion'", HISTORY)
        .on_query("GROUP BY cc.from_ver", COUNTS)
    )


def test_history_counts_and_hashes() -> None:
    reg = FakeRegistry()
    reg.put({"PK": "DOC#MFDS#" + DOC, "SK": "VER#2024-08-01", "version_id": "2024-08-01",
             "content_hash": "sha256:" + "d" * 64})  # fmt: skip
    out = V.get_revision_history(_deps(_history_sql(), reg), {"doc_id": DOC})
    _valid("get_revision_history", out)
    by = {v["version_id"]: v for v in out["versions"]}
    assert [v["version_id"] for v in out["versions"]] == ["2019-01-01", "2021-03-01", "2024-08-01"]
    assert (by["2021-03-01"]["substantive"], by["2021-03-01"]["editorial"]) == (1, 2)
    # the deleted row (to_ver '') counts for the version after its from_ver
    assert by["2024-08-01"]["substantive"] == 4
    assert by["2019-01-01"]["compared"] is False
    assert by["2024-08-01"]["content_hash"].startswith("sha256:")
    assert by["2024-08-01"]["valid_to"] == "9999-12-31"
    assert out["not_confirmed"] is False


def test_history_window_and_zero_rows() -> None:
    sql = FakeSql().on_query("label = 'RegulationVersion'", [])
    out = V.get_revision_history(_deps(sql), {"doc_id": "NONE", "from": "2020-01-01"})
    _valid("get_revision_history", out)
    assert out["versions"] == []
    assert out["not_confirmed"] is True
    params = sql.calls[0].args["params"]
    assert params["from_ymd"] == 20200101
    assert params["to_ymd"] is None
    assert len(sql.calls) == 1  # no count query for 0 versions


def test_history_rejects_bad_input() -> None:
    with pytest.raises(InvalidError):
        V.get_revision_history(_deps(FakeSql()), {})
    with pytest.raises(InvalidError):
        V.get_revision_history(_deps(FakeSql()), {"doc_id": DOC, "from": "2024-01-01",
                                                  "to": "2020-01-01"})  # fmt: skip
    with pytest.raises(InvalidError):
        V.get_revision_history(_deps(FakeSql()), {"doc_id": DOC, "to": "2024-13-01"})


def test_history_survives_a_registry_failure() -> None:
    class Broken(FakeRegistry):
        def query(self, pk: str, sk_prefix: Any = None, *, index: Any = None) -> list[Any]:
            raise UnavailableError("throttled")

    out = V.get_revision_history(_deps(_history_sql(), Broken()), {"doc_id": DOC})
    assert all(v["content_hash"] is None for v in out["versions"])


CHANGE = {
    "clause_key": KEY,
    "from_key": None,
    "from_ver": "2021-03-01",
    "to_ver": "2024-08-01",
    "change_type": "modified",
    "change_class": "substantive",
    "match_method": "key",
    "match_score": 0.912345,
    "summary": "보고 기한 변경",
    "evidence_from": "7일 이내에",
    "evidence_to": "지체 없이",
    "text_from": TEXT_V1,
    "text_to": TEXT_V2,
}


def test_compare_by_clause_key() -> None:
    sql = FakeSql().on_query("meta.clause_change", [CHANGE])
    out = V.compare_versions(
        _deps(sql), {"clause_key": KEY, "from_ver": "2021-03-01", "to_ver": "2024-08-01"}
    )
    _valid("compare_versions", out)
    change = out["changes"][0]
    assert change["match_score"] == 0.9123
    assert "[-7일 이내에-]" in change["diff"]
    assert "{+지체 없이+}" in change["diff"]
    assert out["doc_id"] is None
    assert out["not_confirmed"] is False
    assert "cc.clause_key = :clause_key" in sql.calls[0].args["sql"]
    assert sql.calls[0].args["params"]["max_rows"] == V.MAX_CHANGES


def test_compare_by_doc_and_zero_rows() -> None:
    sql = FakeSql().on_query("meta.clause_change", [])
    out = V.compare_versions(
        _deps(sql), {"doc_id": DOC, "from_ver": "2019-01-01", "to_ver": "2024-08-01"}
    )
    _valid("compare_versions", out)
    assert out["changes"] == []
    assert out["not_confirmed"] is True
    assert "cc.doc_id = :doc_id" in sql.calls[0].args["sql"]


@pytest.mark.parametrize(
    "args",
    [
        {"from_ver": "2021-03-01", "to_ver": "2024-08-01"},  # neither key nor doc
        {"clause_key": KEY, "from_ver": "2024-08-01", "to_ver": "2021-03-01"},  # reversed
        {"clause_key": KEY, "from_ver": "2024-08-01", "to_ver": "2024-08-01"},  # same
        {"clause_key": KEY, "from_ver": "20240801", "to_ver": "2024-09-01"},  # bad id
        {"clause_key": KEY, "to_ver": "2024-09-01"},  # missing from_ver
    ],
)
def test_compare_rejects_bad_input(args: dict[str, Any]) -> None:
    with pytest.raises(InvalidError):
        V.compare_versions(_deps(FakeSql()), args)


def test_word_diff() -> None:
    assert V.word_diff(None, "a") is None
    assert V.word_diff("a b", "a b") is None
    long_old = " ".join("w" + str(i) for i in range(30)) + " old"
    long_new = " ".join("w" + str(i) for i in range(30)) + " new"
    diff = V.word_diff(long_old, long_new)
    assert diff is not None
    assert diff.startswith("… w26")
    assert diff.endswith("[-old-] {+new+}")
    huge = V.word_diff("x " * 10, " ".join("y" + str(i) for i in range(400)))
    assert huge is not None
    assert len(huge) == V.DIFF_MAX_CHARS
    assert huge.endswith("…")


SOURCE_ROWS: list[dict[str, Any]] = [
    {"source": "FDA", "doc_id": "FDA-21CFR211", "title": "21 CFR Part 211", "lifecycle": None,
     "replaced_by": None, "version_id": "2023-01-01", "valid_from": 20230101},
    {"source": "MFDS", "doc_id": DOC, "title": "의약품 제조 및 품질관리에 관한 규정",
     "lifecycle": "withdrawn", "replaced_by": "MFDS-GMP-REG2", "version_id": None,
     "valid_from": None},
]  # fmt: skip


def test_list_sources_with_fetched_at() -> None:
    reg = FakeRegistry()
    reg.put({"PK": "DOC#FDA#FDA-21CFR211", "SK": "DOC", "last_checked_at": "2026-12-01T00:00:00Z"})
    sql = FakeSql().on_query("label = 'Regulation'", SOURCE_ROWS)
    out = V.list_sources(_deps(sql, reg), {"agency": "fda"})
    _valid("list_sources", out)
    assert out["agency"] == "FDA"
    assert sql.calls[0].args["params"]["agency"] == "FDA"
    fda, mfds = out["sources"]
    assert fda["fetched_at"] == "2026-12-01T00:00:00Z"
    assert fda["status"] == "final"
    assert fda["latest_valid_from"] == "2023-01-01"
    assert mfds["status"] == "withdrawn"
    assert mfds["fetched_at"] is None


def test_list_sources_zero_rows_and_offset() -> None:
    empty = V.list_sources(_deps(FakeSql().on_query("label = 'Regulation'", [])), {})
    _valid("list_sources", empty)
    assert empty["not_confirmed"] is True
    assert empty["agency"] is None
    sql = FakeSql().on_query("label = 'Regulation'", SOURCE_ROWS)
    out = V.list_sources(_deps(sql), {"offset": 1})
    assert [s["doc_id"] for s in out["sources"]] == [DOC]
    with pytest.raises(InvalidError):
        V.list_sources(_deps(sql), {"offset": -1})
    with pytest.raises(InvalidError):
        V.list_sources(_deps(sql), {"agency": "  "})


def test_call_tool_envelopes() -> None:
    sql = FakeSql().on_query("meta.clause_change", [CHANGE])
    env = call_tool(
        "compare_versions",
        {"clause_key": KEY, "from_ver": "2021-03-01", "to_ver": "2024-08-01", "junk": 1},
        _deps(sql),
    )
    assert env["status"] == "ok"
    assert env["result"]["changes"][0]["clause_key"] == KEY
    bad = call_tool("get_revision_history", {}, _deps(sql))
    assert bad["status"] == "error"
    assert bad["error"]["code"] == "INVALID"
    down = call_tool("list_sources", {}, _deps(FakeSql()))  # no scripted rows -> UNAVAILABLE
    assert down["status"] == "error"
    assert down["error"]["code"] == "UNAVAILABLE"


@pytest.mark.parametrize(
    ("args", "hint"),
    [
        ({"query": "일탈", "top_k": 11}, "top_k는 10 이하"),
        ({"query": "일탈", "kb": "compare"}, "kb: main"),
    ],
)
def test_check_limits_refuse_search_over_the_cedar_limits(args: dict[str, Any], hint: str) -> None:
    """L02 defence: top_k > 10 and kb = compare are INVALID before the schema (Cedar P4 · P5)."""
    with pytest.raises(InvalidError) as e:
        check_limits("search_clauses", args, {"rqa_role": "admin"})
    assert e.value.hint == hint
    check_limits("search_clauses", {"query": "일탈", "top_k": 10, "kb": "main"})

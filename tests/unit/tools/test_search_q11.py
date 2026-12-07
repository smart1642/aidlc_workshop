"""search_clauses Q11 steps on fake ports (09 2.1 steps 3-10, D-060 · D-062 · D-082 · D-130~D-132):
translated query + RRF, rerank and its fallback, per-document cap, folding, agency relaxing,
the full code channel and the run trace the eval comparison reads."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest

from rqa_common import config
from rqa_common.adapters.fake import FakeRerank, FakeSql, FakeVectorSearch
from rqa_common.errors import ConfigError, InvalidError, ThrottledError
from tests.unit.tools.rows import clause_row
from tools.common import ToolDeps
from tools.search import impl

TODAY = date(2026, 12, 6)


def _row(doc: str, path: str = "1.1", source: str = "EMA", **kw: Any) -> dict[str, Any]:
    return clause_row(
        "2024-08-01", key=source + "/" + doc + "/" + path, doc_id=doc, source=source, **kw
    )


def _hit(row: dict[str, Any], score: float, piece: int = 1, **meta: Any) -> dict[str, Any]:
    return {
        "text": "[" + row["doc_id"] + " | " + str(piece) + "]\n본문 " + row["clause_ver_id"],
        "score": score,
        "metadata": {
            "clause_ver_id": row["clause_ver_id"],
            "piece_no": piece,
            "doc_id": row["doc_id"],
            **meta,
        },
    }


def _sql(*rows: dict[str, Any]) -> FakeSql:
    return (
        FakeSql()
        .on_query(r"label = 'Regulation' AND n.in_source\s+AND length", [])
        .on_query(r"lifecycle' = 'withdrawn'", [])
        .on_query(r"clause_ver_id = ANY\(:ids", list(rows))
    )


def _deps(sql: FakeSql, kb: FakeVectorSearch, rerank: FakeRerank | None = None) -> ToolDeps:
    return ToolDeps(sql=sql, kb=kb, today=lambda: TODAY, rerank=rerank)


@pytest.fixture
def override(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Change start values for one test (thresholds() as the impl sees it)."""

    def apply(**values: Any) -> None:
        real = config.thresholds()
        merged = {k: real[k] for k in real}
        merged.update({k.replace("__", "."): v for k, v in values.items()})
        monkeypatch.setattr(impl, "thresholds", lambda: config.Thresholds(merged))

    return apply


A, B, C = _row("DOC-A"), _row("DOC-B"), _row("DOC-C")
IDS = [r["clause_ver_id"] for r in (A, B, C)]


def _ids(out: dict[str, Any]) -> list[str]:
    return [i["clause_ver_id"] for i in out["items"]]


# --- rerank -------------------------------------------------------------------------------------


def test_rerank_reorders_and_marks_the_score_source(capsys: pytest.CaptureFixture[str]) -> None:
    kb = FakeVectorSearch().script(None, [_hit(A, 0.9), _hit(B, 0.8), _hit(C, 0.7)])
    rr = FakeRerank().script({IDS[2]: 0.95, IDS[0]: 0.4, IDS[1]: 0.2})
    run = impl.run_search(_deps(_sql(A, B, C), kb, rr), {"query": "q", "top_k": 3})
    out = run.result
    assert _ids(out) == [IDS[2], IDS[0], IDS[1]]
    assert {i["score_source"] for i in out["items"]} == {"rerank"}
    assert out["items"][0]["score"] == 0.95
    assert out["rerank_fallback"] is False
    assert out["schema_version"] == "1.2"
    assert run.before.candidates == IDS  # KB order before rerank (r@30 place)
    assert run.before.reranked is True
    assert rr.calls[0].args == {"query": "q", "n": 3, "k": 3}
    out_lines = capsys.readouterr().out.splitlines()
    lines = [json.loads(x) for x in out_lines if "rerank_calls" in x]
    assert lines
    assert (lines[-1]["rerank_calls"], lines[-1]["rerank_fallback"]) == (1, 0)


def test_rerank_failure_retries_once_then_keeps_the_kb_order(
    capsys: pytest.CaptureFixture[str],
) -> None:
    kb = FakeVectorSearch().script(None, [_hit(A, 0.9), _hit(B, 0.8), _hit(C, 0.7)])
    rr = FakeRerank().script({IDS[2]: 0.99}).fail(2)
    out = impl.search_clauses(_deps(_sql(A, B, C), kb, rr), {"query": "q", "top_k": 3})
    assert len(rr.calls) == 2  # first try + search.rerank.retries (1)
    assert _ids(out) == IDS
    assert out["rerank_fallback"] is True
    assert {i["score_source"] for i in out["items"]} == {"kb"}
    logged = capsys.readouterr().out
    assert '"rerank_fallback": 1' in logged
    assert '"event": "rerank_fallback"' in logged

    once = FakeRerank().script({IDS[2]: 0.99}).fail(1)
    out = impl.search_clauses(_deps(_sql(A, B, C), kb, once), {"query": "q", "top_k": 3})
    assert out["rerank_fallback"] is False  # the retry worked
    assert _ids(out)[0] == IDS[2]


def test_a_non_retryable_rerank_error_falls_back_without_retry() -> None:
    kb = FakeVectorSearch().script(None, [_hit(A, 0.9), _hit(B, 0.8)])
    rr = FakeRerank().fail(1, InvalidError("bad request"))
    out = impl.search_clauses(_deps(_sql(A, B), kb, rr), {"query": "q"})
    assert len(rr.calls) == 1
    assert out["rerank_fallback"] is True


def test_rerank_off_without_adapter_or_when_disabled(override: Any) -> None:
    kb = FakeVectorSearch().script(None, [_hit(A, 0.9), _hit(B, 0.8)])
    out = impl.search_clauses(_deps(_sql(A, B), kb), {"query": "q"})
    assert (out["rerank_fallback"], out["items"][0]["score_source"]) == (False, "kb")
    override(search__rerank__enabled=False)
    rr = FakeRerank()
    out = impl.search_clauses(_deps(_sql(A, B), kb, rr), {"query": "q"})
    assert rr.calls == []
    assert out["items"][0]["score_source"] == "kb"


def test_rerank_query_language_modes(override: Any) -> None:
    kb = FakeVectorSearch().script(None, [_hit(A, 0.9), _hit(B, 0.8)])
    args = {"query": "일탈 보고", "lang": "ko", "query_translated": "deviation report"}
    override(search__rerank__query="max")
    rr = FakeRerank()
    impl.search_clauses(_deps(_sql(A, B), kb, rr), args)
    assert [c.args["query"] for c in rr.calls] == ["일탈 보고", "deviation report"]
    override(search__rerank__query="en")
    rr = FakeRerank()
    impl.search_clauses(_deps(_sql(A, B), kb, rr), args)
    assert [c.args["query"] for c in rr.calls] == ["deviation report"]
    override(search__rerank__query="sideways")
    with pytest.raises(ConfigError):
        impl.search_clauses(_deps(_sql(A, B), kb, FakeRerank()), args)


def test_rerank_text_is_the_best_piece_and_its_neighbours() -> None:
    group = {"best_piece": 2, "texts": {1: "one", 2: "two", 3: "three", 5: "five"}, "text": "two"}
    assert impl.rerank_text(group, 100) == "one\ntwo\nthree"
    assert impl.rerank_text(group, 5) == "one\nt"
    assert impl.rerank_text({"best_piece": None, "texts": {}, "text": " solo "}, 100) == "solo"


# --- translated query ---------------------------------------------------------------------------


def test_translated_query_retrieves_twice_and_merges_with_rrf() -> None:
    kb = (
        FakeVectorSearch()
        .script("일탈 보고", [_hit(A, 0.9), _hit(B, 0.5, piece=1)])
        .script("deviation report", [_hit(B, 0.95, piece=2), _hit(C, 0.4)])
    )
    args = {"query": "일탈 보고", "query_translated": "deviation report", "top_k": 3}
    out = impl.search_clauses(_deps(_sql(A, B, C), kb), args)
    assert [c.args["query"] for c in kb.calls] == ["일탈 보고", "deviation report"]
    assert out["queries"] == ["일탈 보고", "deviation report"]
    assert _ids(out) == [IDS[1], IDS[0], IDS[2]]  # B is in both lists
    b = out["items"][0]
    assert (b["score"], b["piece_nos"]) == (0.95, [1, 2])  # best score, union of pieces


def test_translated_query_equal_to_the_query_is_ignored_and_must_be_text() -> None:
    kb = FakeVectorSearch().script(None, [_hit(A, 0.9)])
    out = impl.search_clauses(_deps(_sql(A), kb), {"query": "q", "query_translated": " q "})
    assert len(kb.calls) == 1
    assert out["queries"] == ["q"]
    with pytest.raises(InvalidError):
        impl.search_clauses(_deps(_sql(A), kb), {"query": "q", "query_translated": 3})


# --- per-document cap and folding ---------------------------------------------------------------


def test_per_document_cap_counts_after_rerank() -> None:
    rows = [_row("DOC-A", path="1." + str(i)) for i in range(1, 5)] + [B]
    hits = [_hit(r, 0.9 - n * 0.1) for n, r in enumerate(rows)]
    rr = FakeRerank().script({B["clause_ver_id"]: 0.99})
    out = impl.search_clauses(
        _deps(_sql(*rows), FakeVectorSearch().script(None, hits), rr), {"query": "q", "top_k": 10}
    )
    ids = _ids(out)
    assert ids[0] == B["clause_ver_id"]
    assert sum(1 for i in out["items"] if i["doc_id"] == "DOC-A") == 3  # search.per_doc_max


def test_same_group_language_and_path_fold_into_dup_members() -> None:
    ema = _row("EMA-PV", path="4.1", source="EMA")
    mfds = _row("MFDS-PV", path="4.1", source="MFDS")
    other_lang = _row("MFDS-PV-KO", path="4.1", source="MFDS")
    other_path = _row("MFDS-PV", path="4.2", source="MFDS")
    hits = [
        _hit(ema, 0.9, language="en", dup_group="ich:Q7"),
        _hit(mfds, 0.8, language="en", dup_group="ich:Q7"),
        _hit(other_lang, 0.7, language="ko", dup_group="ich:Q7"),
        _hit(other_path, 0.6, language="en", dup_group="ich:Q7"),
    ]
    kb = FakeVectorSearch().script(None, hits)
    out = impl.search_clauses(_deps(_sql(ema, mfds, other_lang, other_path), kb), {"query": "q"})
    assert _ids(out) == [
        ema["clause_ver_id"],
        other_lang["clause_ver_id"],
        other_path["clause_ver_id"],
    ]
    assert out["items"][0]["dup_members"] == [
        {"clause_ver_id": mfds["clause_ver_id"], "agency": "MFDS"}
    ]
    assert "dup_members" not in out["items"][1]

    # filter.agency (agency comparison): no folding
    out = impl.search_clauses(
        _deps(_sql(ema, mfds, other_lang, other_path), kb),
        {"query": "q", "filter": {"agency": ["EMA", "MFDS"]}, "top_k": 3},
    )
    assert mfds["clause_ver_id"] in _ids(out)
    assert all("dup_members" not in i for i in out["items"])


# --- agency relaxing ----------------------------------------------------------------------------


def test_too_few_agency_results_search_again_without_the_agency_filter() -> None:
    fda = _row("FDA-1", source="FDA")
    kb = FakeVectorSearch().script(None, [_hit(fda, 0.9), _hit(A, 0.8)])
    sql = _sql(A, fda)
    run = impl.run_search(_deps(sql, kb), {"query": "q", "filter": {"agency": ["EMA"]}, "top_k": 3})
    out = run.result
    assert len(kb.calls) == 2
    first, second = (c.args["filters"]["all"] for c in kb.calls)
    assert any(c["key"] == "agency" for c in first)
    assert not any(c["key"] == "agency" for c in second)
    assert out["applied_filter"]["agency_relaxed"] is True
    assert out["applied_filter"]["agency"] == ["EMA", "EC"]  # agency group (D-030) kept
    assert run.relaxed is not None
    assert set(_ids(out)) == {A["clause_ver_id"], fda["clause_ver_id"]}


def test_low_best_rerank_score_relaxes_but_kb_scores_and_fallback_do_not() -> None:
    hits = [_hit(A, 0.9), _hit(B, 0.8)]
    args = {"query": "q", "filter": {"agency": ["EMA"]}, "top_k": 2}
    low = FakeRerank().script({IDS[0]: 0.1, IDS[1]: 0.05})  # under search.tau.rerank 0.3
    kb = FakeVectorSearch().script(None, hits)
    assert impl.search_clauses(_deps(_sql(A, B), kb, low), args)["applied_filter"]["agency_relaxed"]
    high = FakeRerank().script({IDS[0]: 0.8, IDS[1]: 0.7})
    kb = FakeVectorSearch().script(None, hits)
    out = impl.search_clauses(_deps(_sql(A, B), kb, high), args)
    assert "agency_relaxed" not in out["applied_filter"]
    assert len(kb.calls) == 1
    kb = FakeVectorSearch().script(None, hits)
    out = impl.search_clauses(_deps(_sql(A, B), kb, FakeRerank().fail(2)), args)
    assert out["rerank_fallback"] is True
    assert "agency_relaxed" not in out["applied_filter"]  # no tau check on KB scores
    kb = FakeVectorSearch().script(None, hits)
    out = impl.search_clauses(_deps(_sql(A, B), kb), {**args, "doc_id": "DOC-A", "top_k": 5})
    assert "agency_relaxed" not in out["applied_filter"]  # doc_id wins: no agency filter


# --- code channel (full form) -------------------------------------------------------------------


def test_code_channel_uses_codes_and_marks_match() -> None:
    cfr = _row("21CFR211", path="211.100(a)", source="FDA", number="211.100(a)")
    sql = (
        FakeSql()
        .on_query(r"mc.codes && :code_set", [cfr])
        .on_query(r"lifecycle' = 'withdrawn'", [])
        .on_query(r"clause_ver_id = ANY\(:ids", [])
    )
    kb = FakeVectorSearch().script(None, [])
    rr = FakeRerank()
    out = impl.search_clauses(
        _deps(sql, kb, rr), {"query": "§ 211.100(a) review", "doc_id": "21CFR211"}
    )
    item = out["items"][0]
    assert (item["match"], item["score"], item["score_source"]) == ("code", 1.0, "kb")
    call = next(c for c in sql.calls if ":code_set" in c.args["sql"])
    # `211.100` is a stored upper prefix of `211.100(a)`: found through codes, not `number`
    assert call.args["params"]["code_set"] == ["211.100"]
    assert call.args["params"]["code"] == "211.100"
    assert "mc.number = :code" in call.args["sql"]  # rows without codes yet
    assert rr.calls == []  # code matches are not reranked
    assert out["applied_filter"]["codes"] == ["211.100"]


def test_rerank_errors_other_than_rqa_errors_also_fall_back() -> None:
    class Broken:
        def top(self, query: str, candidates: list[dict[str, Any]], k: int) -> list[dict[str, Any]]:
            raise RuntimeError("socket closed")

    kb = FakeVectorSearch().script(None, [_hit(A, 0.9)])
    deps = ToolDeps(sql=_sql(A), kb=kb, today=lambda: TODAY, rerank=Broken())
    assert impl.search_clauses(deps, {"query": "q"})["rerank_fallback"] is True
    thr = FakeRerank().fail(5, ThrottledError("slow"))
    assert impl.search_clauses(_deps(_sql(A), kb, thr), {"query": "q"})["rerank_fallback"] is True
    assert len(thr.calls) == 2

"""Citation check (09 5.1 · 5.3, GR-24 · GR-30): every step, normalization, recompose."""

from __future__ import annotations

from typing import Any

import pytest

from agent.sanitize import norm
from agent.verify import code_checks, quote_in_text, verify
from tests.unit.agent.conftest import CV_NEW, CV_OLD, returned

TEXT_NEW = "제조업자는 중대한 일탈이 발생한 경우 지체 없이 품질책임자에게 보고하여야 한다."
TEXT_OLD = "제조업자는 중대한 일탈을 확인한 경우 7일 이내에 보고하여야 한다."
RECORDS: dict[str, dict[str, Any]] = {
    CV_NEW: {
        "clause_key": "MFDS/MFDS-GMP-REG/제12조의2",
        "version_id": "2024-08-01",
        "valid_from": "2024-08-01",
        "valid_to": "9999-12-31",
        "doc_status": "final",
        "source_url": "https://example.org/a",
        "text": TEXT_NEW,
        "text_sha": "sha256:new",
        "trust": "web_official",
        "agency": "MFDS",
        "section_path": ["제12조의2"],
    },
    CV_OLD: {
        "clause_key": "MFDS/MFDS-GMP-REG/제12조의2",
        "version_id": "2021-03-01",
        "valid_from": "2021-03-01",
        "valid_to": "2024-08-01",
        "doc_status": "final",
        "source_url": "https://example.org/a",
        "text": TEXT_OLD,
        "text_sha": "sha256:old",
    },
}
TODAY = "2026-03-01"


def _compose(*cites: tuple[int, str, str], answer: str | None = None) -> dict[str, Any]:
    ns = " ".join("[" + str(n) + "]" for n, _, _ in cites)
    return {
        "answer": answer if answer is not None else "답입니다 " + ns + ".",
        "citations": [{"n": n, "clause_ver_id": c, "quote": q} for n, c, q in cites],
        "cannot_answer": False,
    }


def _verify(compose: dict[str, Any], ret: Any, records: Any = None, **kw: Any) -> Any:
    kw.setdefault("include_draft", False)
    kw.setdefault("today", TODAY)
    return verify(compose, ret, records or RECORDS, **kw)


def test_pass_fills_display_fields_from_the_cache() -> None:
    ret = returned((CV_NEW, "search_clauses", None, 0.72))
    cite = (1, CV_NEW, "지체 없이 품질책임자에게 보고")
    compose = _compose(cite)
    compose["citations"][0]["valid_to"] = "2099-01-01"  # a model value is ignored
    r = _verify(compose, ret)
    assert not r.cannot_answer
    assert r.citations[0]["valid_to"] == "9999-12-31"
    assert r.citations[0]["agency"] == "MFDS"
    assert r.confidence == pytest.approx(0.72)


def test_not_returned_is_dropped_and_nothing_left_is_cannot_answer() -> None:
    compose = _compose((1, CV_NEW, "지체 없이 품질책임자에게 보고"))
    assert _verify(compose, {}).need_recompose  # [1] has no citation left: one recompose
    r = _verify(compose, {}, recomposed=True)
    assert r.cannot_answer
    assert r.dropped[0]["why"] == "not_returned"


def test_version_outside_the_window_of_its_path() -> None:
    ret = returned((CV_OLD, "search_clauses", None, 0.9))  # today: the old version is closed
    r = _verify(_compose((1, CV_OLD, "7일 이내에 보고하여야 한다")), ret, recomposed=True)
    assert r.cannot_answer
    assert r.dropped[0]["why"] == "version"


def test_as_of_path_keeps_the_old_version() -> None:
    ret = returned((CV_OLD, "search_clauses", "2022-03-31", 0.9))
    r = _verify(_compose((1, CV_OLD, "7일 이내에 보고하여야 한다")), ret)
    assert not r.cannot_answer


def test_revision_chain_path_skips_the_window_and_both_versions_pass() -> None:
    ret = returned((CV_NEW, "revision_chain", None, 1.0), (CV_OLD, "revision_chain", None, 0.9))
    compose = _compose(
        (1, CV_NEW, "지체 없이 품질책임자에게 보고"), (2, CV_OLD, "7일 이내에 보고하여야 한다")
    )
    r = _verify(compose, ret)
    assert [c["clause_ver_id"] for c in r.citations] == [CV_NEW, CV_OLD]
    assert not r.low_edge


def test_low_edge_confidence_is_flagged() -> None:
    ret = returned((CV_OLD, "revision_chain", None, 0.5))
    r = _verify(_compose((1, CV_OLD, "7일 이내에 보고하여야 한다")), ret)
    assert r.low_edge


def test_one_passing_path_is_enough() -> None:
    ret = returned((CV_OLD, "search_clauses", None, 0.9), (CV_OLD, "get_clause", "2022-01-01", 1.0))
    r = _verify(_compose((1, CV_OLD, "7일 이내에 보고하여야 한다")), ret)
    assert not r.cannot_answer
    assert r.confidence == 1.0


def test_draft_only_with_include_draft() -> None:
    records = {CV_NEW: {**RECORDS[CV_NEW], "doc_status": "draft"}}
    ret = returned((CV_NEW, "search_clauses", None, 0.8))
    compose = _compose((1, CV_NEW, "지체 없이 품질책임자에게 보고"))
    assert _verify(compose, ret, records, recomposed=True).cannot_answer
    assert not _verify(compose, ret, records, include_draft=True).cannot_answer


def test_quote_not_in_text_and_too_short() -> None:
    ret = returned((CV_NEW, "search_clauses", None, 0.8))
    r = _verify(_compose((1, CV_NEW, "즉시 식약처장에게 통보하여야 한다")), ret)
    assert r.dropped[0]["why"] == "quote"
    assert not quote_in_text("보고 하여", RECORDS[CV_NEW])  # under 8 characters without spaces


def test_normalization_spaces_quotes_hyphens() -> None:
    record = {"text": "The “batch record” must be re-\nviewed   before re‐lease."}
    assert quote_in_text('"batch record" must be reviewed before re-lease', record)
    assert norm("a  b") == "a b"
    assert norm("fullＡ") == "fullA"


def test_quote_from_table_html() -> None:
    record = {
        "text": "표 참조",
        "text_html": "<table><tr><td>보관 기간</td><td>3년간 보관</td></tr></table>",
    }
    assert quote_in_text("보관 기간 3년간 보관", record)
    assert not quote_in_text("<td>보관 기간</td>", record)


def test_unused_citation_is_dropped_silently() -> None:
    ret = returned((CV_NEW, "search_clauses", None, 0.8), (CV_OLD, "revision_chain", None, 0.9))
    compose = _compose(
        (1, CV_NEW, "지체 없이 품질책임자에게 보고"),
        (2, CV_OLD, "7일 이내에 보고하여야 한다"),
        answer="답입니다 [1].",
    )
    r = _verify(compose, ret)
    assert [c["n"] for c in r.citations] == [1]
    assert r.dropped[0]["why"] == "unused"


def test_orphan_number_asks_one_recompose_then_cannot_answer() -> None:
    ret = returned((CV_NEW, "search_clauses", None, 0.8))
    compose = _compose(
        (1, CV_NEW, "지체 없이 품질책임자에게 보고"),
        (2, CV_NEW, "존재하지 않는 인용 문장입니다"),
    )
    first = _verify(compose, ret)
    assert first.need_recompose
    assert first.dropped[0]["why"] == "quote"
    second = _verify(compose, ret, recomposed=True)
    assert second.cannot_answer
    assert not second.need_recompose


def test_model_cannot_answer_wins() -> None:
    ret = returned((CV_NEW, "search_clauses", None, 0.8))
    compose = _compose((1, CV_NEW, "지체 없이 품질책임자에게 보고"))
    compose["cannot_answer"] = True
    assert _verify(compose, ret).cannot_answer


def test_score_out_of_range_gives_no_confidence() -> None:
    ret = returned((CV_NEW, "search_clauses", None, 3.5))
    r = _verify(_compose((1, CV_NEW, "지체 없이 품질책임자에게 보고")), ret)
    assert r.confidence is None


def test_code_checks_records_uncited_and_numbers() -> None:
    citations = [{"n": 1, "clause_ver_id": CV_OLD}]
    checks = code_checks("7일 이내에 보고합니다 [1]. 10일도 됩니다.", citations, RECORDS, [])
    assert checks["uncited_ratio"] == 0.5
    assert checks["numeric_mismatch"] == 1
    assert code_checks("", [], RECORDS, []) == {"uncited_ratio": 0.0, "numeric_mismatch": 0}
    steps = [{"valid_from": "2021-03-01"}]
    assert code_checks("2021-03-01부터 [1].", citations, RECORDS, steps)["numeric_mismatch"] == 0

"""rqa_common.dates: ladder, phrases, safety rules, approval, codes (06-collect-dates.md 10.7).

Every text here is invented for the test (no real document text). Python 3.9 syntax: the file
also runs in the 3.9 venv (make test-py39).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import pytest

from rqa_common import dates
from rqa_common.enums import pick_check_needed
from rqa_common.errors import ConfigError

pytestmark = pytest.mark.py39

FETCHED = datetime(2026, 12, 6, 1, 0, tzinfo=timezone.utc)
SITE_RULE = {
    "name": "effective_date",
    "where": "text",
    "regex": r"Applies from\s*(?P<date>.{4,30})",
    "basis": "text_effective",
}


@pytest.fixture(scope="module")
def limits() -> dates.DateLimits:
    from rqa_common.config import thresholds

    return dates.DateLimits.from_thresholds(thresholds())


def run(
    limits: dates.DateLimits,
    *,
    rules: Optional[dict[str, Any]] = None,
    kind: str = "regulation",
    **kw: Any,
) -> dates.DateResult:
    args: dict[str, Any] = {
        "api_fields": None,
        "page_html": None,
        "text_head": None,
        "text_tail": None,
        "file_name": None,
        "fetched_at": FETCHED,
        "suspect_block": False,
        "limits": limits,
    }
    args.update(kw)
    cfg = {"source": "EMA", "date_rules": rules} if rules is not None else {"source": "EMA"}
    return dates.identify_dates(cfg, {"kind": kind}, **args)


def rejected(result: dates.DateResult) -> dict[Optional[str], Optional[str]]:
    """value (or snippet when there is no value) -> rejected."""
    return {(c["value"] or c["snippet"]): c["rejected"] for c in result.candidates}


# --- evidence ladder: six ranks -------------------------------------------------------------------


def test_rank1_api_fields_only(limits: dates.DateLimits) -> None:
    api = {
        "effective_date": "2024-08-01",
        "published_at": "2024-07-15",
        "revision_kind": "일부개정",
        "promulgation_no": "20592",
    }
    r = run(limits, api_fields=api)
    assert (r.effective_date, r.revised_date, r.published_at) == (
        "2024-08-01",
        "2024-07-15",
        "2024-07-15",
    )
    assert (r.date_basis, r.confidence, r.version_basis) == ("api_field", 0.95, "effective")
    assert r.version_label == "제20592호"
    assert r.check_needed == ()
    assert r.date_snippet == "effective_date: 2024-08-01"


def test_rank1_korean_api_names_enacted_and_repeal(limits: dates.DateLimits) -> None:
    api = {
        "시행일자": "20100101",
        "공포일자": "20091201",
        "제개정구분명": "제정",
        "폐지일자": "20251231",
    }
    r = run(limits, api_fields=api)
    assert (r.enacted_date, r.effective_date, r.repealed_date) == (
        "2009-12-01",
        "2010-01-01",
        "2025-12-31",
    )
    assert r.revised_date is None


def test_rank2_text_beats_file_name(limits: dates.DateLimits) -> None:
    r = run(
        limits,
        text_head="제1조(목적) ...\n이 고시는 2024년 8월 1일부터 시행한다.",
        file_name="notice_20230105.pdf",
    )
    assert (r.effective_date, r.date_basis, r.confidence) == ("2024-08-01", "text_effective", 0.95)
    assert r.published_at == "2023-01-05"  # another field: the file name is still read
    assert "2024년 8월 1일부터 시행" in r.date_snippet
    file_cand = next(c for c in r.candidates if c["basis"] == "file_name")
    assert file_cand["rejected"] is None  # chosen for published_at (no stronger evidence)


def test_rank2_beats_rank5_on_the_same_field(limits: dates.DateLimits) -> None:
    r = run(limits, text_head="Document issued on 1 March 2021", file_name="g_2020-01-01.pdf")
    assert (r.published_at, r.date_basis) == ("2021-03-01", "text")
    assert rejected(r)["2020-01-01"] == "lower_rank"


def test_rank3_page_field_from_an_approved_rule(limits: dates.DateLimits) -> None:
    html = (
        "<html><body><div class='meta other'><span>Legal effective date</span>"
        "<b>25 August 2023</b></div><div class='meta'>Published 1 May 2020</div></body></html>"
    )
    rule = {
        "name": "effective_date",
        "where": "page",
        "selector": "body div.meta",
        "label": "legal effective date",
        "basis": "page_field",
    }
    r = run(limits, page_html=html, rules={"approved": True, "fields": [rule]})
    assert (r.effective_date, r.date_basis, r.confidence) == ("2023-08-25", "page_field", 0.9)
    assert r.date_snippet.startswith("Legal effective date")


def test_rank4_body_document_date(limits: dates.DateLimits) -> None:
    r = run(limits, text_head="Fake guideline\nDocument issued on 1 March 2021\n1. Scope")
    assert (r.published_at, r.date_basis, r.confidence, r.version_basis) == (
        "2021-03-01",
        "text",
        0.8,
        "issue",
    )
    assert r.effective_date is None
    assert r.revised_date is None  # published_at never fills revised_date (D-102)


def test_rank5_file_name_only_is_low_confidence(limits: dates.DateLimits) -> None:
    r = run(limits, file_name="fake_guide_2021.03.01.pdf")
    assert (r.published_at, r.date_basis, r.confidence) == ("2021-03-01", "file_name", 0.7)
    assert r.confidence < limits.low_confidence
    assert run(limits, file_name="guide_01-03-2021.pdf").published_at is None  # day-first


def test_rank6_nothing_found_falls_back_to_collection(limits: dates.DateLimits) -> None:
    r = run(limits, text_head="A text without any date at all.")
    assert all(v is None for v in r.date_fields().values())
    assert (r.date_basis, r.date_snippet, r.confidence, r.version_basis) == (
        "collection",
        "",
        0.3,
        "collection",
    )
    assert r.check_needed == ("pattern_missing",)


# --- Korean phrases -------------------------------------------------------------------------------


def test_korean_effective_phrase_and_header(limits: dates.DateLimits) -> None:
    head = "[시행 2024. 8. 1.] [가짜처고시 제2024-50호, 2024. 7. 15., 일부개정]\n제1조(목적)"
    r = run(limits, text_head=head)
    assert (r.effective_date, r.revised_date, r.published_at) == (
        "2024-08-01",
        "2024-07-15",
        "2024-07-15",
    )
    assert r.version_label == "가짜처고시 제2024-50호"


def test_on_publication_uses_the_api_date_or_is_dropped(limits: dates.DateLimits) -> None:
    text = "부칙\n이 법은 공포한 날부터 시행한다."
    with_api = run(limits, text_head=text, api_fields={"published_at": "2024-02-06"})
    assert (with_api.effective_date, with_api.date_basis) == ("2024-02-06", "text_effective")
    without = run(limits, text_head=text)
    assert without.effective_date is None
    assert "relative" in rejected(without).values()
    assert without.check_needed == ("pattern_missing",)


def test_proviso_clause_dates_are_left_to_parse(limits: dates.DateLimits) -> None:
    text = (
        "이 고시는 2024년 8월 1일부터 시행한다. 다만, 제5조의 개정규정은 2025년 1월 1일부터 "
        "시행한다."
    )
    r = run(limits, text_head=text)
    assert r.effective_date == "2024-08-01"
    assert r.check_needed == ()
    assert "2025-01-01" not in [c["value"] for c in r.candidates if c["field"] == "effective_date"]


def test_effective_phrase_only_in_the_tail(limits: dates.DateLimits) -> None:
    r = run(
        limits,
        text_head="제1조(목적) 이 고시는 가짜 규정이다.",
        text_tail="부칙\n이 고시는 2023. 3. 1.부터 시행한다.",
    )
    assert (r.effective_date, r.date_basis) == ("2023-03-01", "text_effective")


# --- English phrases ------------------------------------------------------------------------------


def test_english_coming_into_effect(limits: dates.DateLimits) -> None:
    r = run(limits, text_head="Date for coming into effect: 25 August 2023\nKeywords: fake")
    assert (r.effective_date, r.date_basis) == ("2023-08-25", "text_effective")


def test_deadline_for_coming_into_operation_takes_the_latest(limits: dates.DateLimits) -> None:
    text = (
        "Deadline for coming into operation: 1 March 2010 (part A)\n"
        "Deadline for coming into operation: 1 March 2011 (part B)\n"
    )
    r = run(limits, text_head=text)
    assert r.effective_date == "2011-03-01"
    assert r.check_needed == ()  # one rule that says which one to take is not a conflict
    assert rejected(r)["2010-03-01"] == "not_picked"


def test_document_issued_on(limits: dates.DateLimits) -> None:
    r = run(limits, text_head="Draft agreed 2 Feb 2019\nDocument issued on August 1, 2024")
    assert r.published_at == "2024-08-01"


def test_first_published_and_revised(limits: dates.DateLimits) -> None:
    text = "First published: 3 May 2001\nLast updated: 9 June 2020\nRevised: 1 July 2015"
    r = run(limits, text_head=text)
    assert (r.enacted_date, r.revised_date) == ("2001-05-03", "2020-06-09")
    assert (r.date_basis, r.version_basis) == ("text", "issue")


# --- safety rules ---------------------------------------------------------------------------------


def test_year_floor(limits: dates.DateLimits) -> None:
    r = run(limits, text_head="Document issued on 1 January 1949")
    assert r.published_at is None
    assert "before_min_year" in rejected(r).values()


def test_future_date_only_from_an_effective_phrase(limits: dates.DateLimits) -> None:
    r = run(
        limits,
        text_head="Document issued on 1 January 2030\nDate for coming into effect: 1 July 2030",
    )
    assert r.published_at is None
    assert rejected(r)["2030-01-01"] == "future"
    assert r.effective_date == "2030-07-01"  # announced in advance: kept


def test_old_effective_phrases_are_history(limits: dates.DateLimits) -> None:
    head = (
        "[가짜처고시 제2024-50호, 2024. 7. 15., 일부개정]\n이 고시는 2024년 8월 1일부터 시행한다."
    )
    tail = "부칙 <제2020-1호>\n이 고시는 2020년 1월 1일부터 시행한다."
    r = run(limits, text_head=head, text_tail=tail)
    assert r.effective_date == "2024-08-01"
    assert rejected(r)["2020-01-01"] == "old_history"
    assert r.check_needed == ()


def test_day_month_order_unknown(limits: dates.DateLimits) -> None:
    r = run(limits, text_head="Document issued on 02-02-2025")
    assert r.published_at is None
    assert "ambiguous_order" in rejected(r).values()
    assert [f.reject for f in dates.find_dates("01/08/2024")] == ["ambiguous_order"]


def test_month_only_goes_to_the_version_label(limits: dates.DateLimits) -> None:
    r = run(limits, text_head="FAKE GUIDANCE FOR INDUSTRY\nOctober 2004\nRevision 1")
    assert r.published_at is None
    assert r.version_label == "October 2004"
    assert "month_only" in rejected(r).values()
    assert r.check_needed == ("pattern_missing",)


def test_relative_phrase_is_never_computed(limits: dates.DateLimits) -> None:
    r = run(limits, text_head="이 법은 공포 후 6개월이 경과한 날부터 시행한다.")
    assert r.effective_date is None
    assert "relative" in rejected(r).values()
    en = run(limits, text_head="This rule becomes effective 30 days after publication.")
    assert "relative" in rejected(en).values()


def test_blocked_page_reads_no_date(limits: dates.DateLimits) -> None:
    r = run(limits, text_head="Date for coming into effect: 1 May 2024", suspect_block=True)
    assert r.effective_date is None
    assert r.candidates == ()
    assert r.check_needed == ("crawl_suspect",)


def test_invalid_calendar_date_is_not_a_candidate() -> None:
    assert dates.find_dates("2024-02-30 and 2024년 13월 1일") == []


# --- forms ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "2024.8.1.",
        "2024. 8. 1.",
        "2024년 8월 1일",
        "20240801",
        "2024-08-01",
        "1 Aug 2024",
        "1 August 2024",
        "August 1, 2024",
        "1st August 2024",
        "Aug. 1, 2024",
    ],
)
def test_date_forms(limits: dates.DateLimits, text: str) -> None:
    assert [f.value for f in dates.find_dates(text)] == ["2024-08-01"]
    assert run(limits, text_head="Document issued on " + text).published_at == "2024-08-01"


def test_notice_numbers_are_not_dates() -> None:
    assert dates.find_dates("제2024-50호 · 제2024-5호") == []


# --- approval -------------------------------------------------------------------------------------


def test_unapproved_rules_do_not_run_and_give_pattern_missing(limits: dates.DateLimits) -> None:
    html = "<table><tr><td class='d'>Effective 1 May 2024</td></tr></table>"
    rule = {"name": "effective_date", "where": "page", "selector": "td.d", "basis": "page_field"}
    r = run(limits, page_html=html, rules={"approved": False, "fields": [rule]})
    assert r.effective_date is None  # generic extractors never read the page
    assert r.check_needed == ("pattern_missing",)
    approved = run(limits, page_html=html, rules={"approved": True, "fields": [rule]})
    assert (approved.effective_date, approved.date_basis) == ("2024-05-01", "page_field")
    assert approved.check_needed == ()
    text = run(
        limits, text_head="Applies from 1 May 2024", rules={"approved": True, "fields": [SITE_RULE]}
    )
    assert (text.effective_date, text.date_basis) == ("2024-05-01", "text_effective")


def test_api_and_generic_extractors_run_without_approval(limits: dates.DateLimits) -> None:
    api_rule = {
        "name": "effective_date",
        "where": "api",
        "field": "enfc",
        "format": "%Y%m%d",
        "basis": "api_field",
    }
    r = run(
        limits, api_fields={"enfc": "20240801"}, rules={"approved": False, "fields": [api_rule]}
    )
    assert (r.effective_date, r.date_basis, r.check_needed) == ("2024-08-01", "api_field", ())
    generic = run(
        limits,
        text_head="Date of coming into effect: 1 May 2024",
        rules={"approved": False, "fields": []},
    )
    assert (generic.effective_date, generic.check_needed) == ("2024-05-01", ())


def test_approved_rules_that_find_nothing_give_collection_only(limits: dates.DateLimits) -> None:
    r = run(limits, text_head="No date here.", rules={"approved": True, "fields": [SITE_RULE]})
    assert (r.effective_date, r.date_basis, r.check_needed) == (
        None,
        "collection",
        ("collection_only",),
    )


def test_site_rules_for_label_and_file_name(limits: dates.DateLimits) -> None:
    rules = {
        "approved": True,
        "fields": [
            {
                "name": "version_label",
                "where": "text",
                "regex": r"(?P<date>Revision \d+)",
                "basis": "text",
            },
            {
                "name": "published_at",
                "where": "file_name",
                "regex": r"_(?P<date>\d{4}_\d{2}_\d{2})",
                "basis": "file_name",
                "pick": "earliest",
            },
            {"name": "version_label", "where": "api", "field": "rev", "basis": "api_field"},
        ],
    }
    r = run(limits, text_head="Revision 3", file_name="g_2021_02_03.pdf", rules=rules)
    assert (r.version_label, r.published_at) == ("Revision 3", "2021-02-03")
    with_api = run(limits, text_head="Revision 3", api_fields={"rev": "R4"}, rules=rules)
    assert with_api.version_label == "R4"  # api rank wins


# --- codes ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(("second", "conflict"), [("8 March 2024", False), ("9 March 2024", True)])
def test_date_conflict_seven_day_boundary(
    limits: dates.DateLimits, second: str, conflict: bool
) -> None:
    text = "Date for coming into effect: 1 March 2024\nLegal effective date: " + second
    r = run(limits, text_head=text)
    assert r.effective_date == "2024-03-01"  # pick first either way
    assert (r.check_needed == ("date_conflict",)) is conflict


def test_list_page_and_priority_with_date_codes(limits: dates.DateLimits) -> None:
    assert run(limits, kind="list_page", text_head="1 May 2024").check_needed == ("list_page",)
    assert pick_check_needed(["collection_only", "date_conflict", "pattern_missing"]) == (
        "date_conflict"
    )
    assert pick_check_needed(["pattern_missing", "collection_only"]) == "pattern_missing"
    assert pick_check_needed(["same_date_review", "date_conflict"]) == "date_conflict"


def test_rows_keep_going_when_a_date_is_missing(limits: dates.DateLimits) -> None:
    texts = ["no date", "Date for coming into effect: 1 May 2024", "", "2024-02-30 only"]
    results = [run(limits, text_head=t or None) for t in texts]
    assert [r.effective_date for r in results] == [None, "2024-05-01", None, None]
    assert [pick_check_needed(r.check_needed) for r in results] == [
        "pattern_missing",
        "",
        "pattern_missing",
        "pattern_missing",
    ]


# --- recompute signature, text split, snippet -----------------------------------------------------


def test_dates_sig_changes_with_approval_rules_and_version() -> None:
    off = dates.dates_sig({"approved": False, "fields": [SITE_RULE]})
    assert off == dates.dates_sig({"approved": False, "fields": [SITE_RULE]})
    on = dates.dates_sig({"approved": True, "fields": [SITE_RULE]})
    assert len({off, on, dates.dates_sig(None)}) == 3
    assert dates.DATES_VERSION != "p02-placeholder"  # P02 rows are recomputed after P03 (7.2)


def test_split_text_and_snippet(limits: dates.DateLimits) -> None:
    short = "x" * (limits.text_head_chars + limits.text_tail_chars)
    assert dates.split_text(short, limits) == (short[: limits.text_head_chars], None)
    long_text = "a" * limits.text_head_chars + "b" * 10 + "c" * limits.text_tail_chars
    head, tail = dates.split_text(long_text, limits)
    assert (head, tail) == ("a" * limits.text_head_chars, "c" * limits.text_tail_chars)
    assert dates.clean_snippet("a\n\n b\t c" + "d" * 400) == ("a b c" + "d" * 400)[:300]


# --- page selector and rule checks ----------------------------------------------------------------


def test_select_subset() -> None:
    html = "<div id='m'><p class='x y' data-k='v'>A<br>B</p><p>C</p></div><p class='x'>D</p>"
    assert dates.select(html, "div p.x") == ["A B"]
    assert dates.select(html, "#m [data-k=v]") == ["A B"]
    assert dates.select(html, "p.x") == ["A B", "D"]
    assert dates.select(html, "span p") == []
    for bad in ("div > p", "p:first-child", "", "p,div", "p..x"):
        with pytest.raises(ConfigError):
            dates.select(html, bad)


@pytest.mark.parametrize(
    "rule",
    [
        {"name": "effective_date", "where": "text", "regex": "(?P<date>[", "basis": "text"},
        {"name": "effective_date", "where": "text", "regex": "no group", "basis": "text"},
        {"name": "effective_date", "where": "page", "basis": "page_field"},
        {"name": "effective_date", "where": "page", "selector": "a > b", "basis": "page_field"},
        {"name": "effective_date", "where": "api", "basis": "api_field"},
        {"name": "effective_date", "where": "sky", "basis": "text"},
    ],
)
def test_check_rules_rejects(rule: dict[str, Any]) -> None:
    with pytest.raises(ConfigError):
        dates.check_rules({"approved": False, "fields": [rule]})


def test_check_rules_accepts_the_draft_shapes() -> None:
    dates.check_rules(None)
    dates.check_rules({"approved": False, "fields": [SITE_RULE]})
    dates.check_rules(
        {
            "approved": False,
            "fields": [
                {"name": "revised_date", "where": "page", "selector": "td.d", "basis": "page_field"}
            ],
        }
    )


# --- explain CLI ----------------------------------------------------------------------------------


def _explain_files(tmp_path: Path) -> None:
    rules = {"approved": False, "fields": [SITE_RULE]}
    sources = {"schema_version": "1.0", "sources": [{"source": "EMA", "date_rules": rules}]}
    (tmp_path / "sources.yaml").write_text(json.dumps(sources), encoding="utf-8")
    (tmp_path / "body.txt").write_text(
        "Applies from 1 May 2024\nDocument issued on 1 March 2024", encoding="utf-8"
    )
    (tmp_path / "api.json").write_text(json.dumps({"published_at": "20240301"}), encoding="utf-8")
    (tmp_path / "page.html").write_text("<p>page</p>", encoding="utf-8")


def test_explain_prints_candidates_and_preview(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.unit.helpers import REPO_ROOT

    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(REPO_ROOT))
    _explain_files(tmp_path)
    args = ["explain", "--source", "EMA", "--sources", "sources.yaml", "--text", "body.txt"]
    more = ["--api", "api.json", "--page", "page.html", "--file-name", "f_2020-01-01.pdf"]
    when = ["--fetched-at", "2026-12-06T10:00:00+09:00"]
    assert dates.main(args + more + when, root=tmp_path) == 0
    out = capsys.readouterr().out
    assert "published_at\t2024-03-01" in out
    assert "effective_date\t-" in out  # the draft rule did not run
    assert "lower_rank" in out
    assert "check_needed\t-" in out
    assert dates.main([*args, "--preview-draft"], root=tmp_path) == 0
    preview = capsys.readouterr().out
    assert preview.startswith("# draft preview")
    assert "effective_date\t2024-05-01" in preview


def test_explain_refuses_paths_outside_and_unknown_source(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _explain_files(tmp_path)
    assert dates.main(["explain", "--source", "EMA", "--sources", "../x.yaml"], root=tmp_path) == 2
    assert (
        dates.main(["explain", "--source", "FDA", "--sources", "sources.yaml"], root=tmp_path) == 2
    )
    assert "outside" in capsys.readouterr().err

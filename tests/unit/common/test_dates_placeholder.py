"""P02 placeholder of rqa_common.dates (06-collect-dates.md 6.3, D-102). P03 replaces the body."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rqa_common import dates
from rqa_common.enums import pick_check_needed

pytestmark = pytest.mark.py39

FETCHED = datetime(2026, 12, 6, 1, 0, tzinfo=timezone.utc)


def _call(**kw: object) -> dates.DateResult:
    args: dict = {
        "api_fields": {"시행일자": "20240801"},
        "page_html": "<p>Legal effective date 1 August 2024</p>",
        "text_head": "이 고시는 2024년 8월 1일부터 시행한다.",
        "file_name": "rule_20240801.pdf",
        "fetched_at": FETCHED,
        "suspect_block": False,
    }
    args.update(kw)
    return dates.identify_dates({"source": "LAW"}, {"doc_id": "X"}, **args)  # type: ignore[arg-type]


def test_placeholder_reads_no_date_and_falls_back_to_collection() -> None:
    result = _call()
    assert all(v is None for v in result.date_fields().values())
    assert (result.date_basis, result.version_basis) == ("collection", "collection")
    assert result.check_needed == ("pattern_missing",)
    assert result.confidence == pytest.approx(0.3)
    assert result.candidates == ()


def test_blocked_page_gets_crawl_suspect_only() -> None:
    result = _call(suspect_block=True)
    assert pick_check_needed(result.check_needed) == "crawl_suspect"
    assert result.effective_date is None


def test_dates_sig_changes_with_approval_and_fields() -> None:
    off = dates.dates_sig({"approved": False, "fields": []})
    assert off == dates.dates_sig(None)
    assert len(off) == 8
    on = dates.dates_sig({"approved": True, "fields": []})
    rule = {"name": "effective_date", "where": "text", "regex": "(?P<date>.+)"}
    with_rule = dates.dates_sig({"approved": True, "fields": [rule]})
    assert len({off, on, with_rule}) == 3
    assert dates.DATES_VERSION == "p02-placeholder"

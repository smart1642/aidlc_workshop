"""rqa_common.dates.resolve_as_of and friends (09-retrieval-agent.md 1.3, D-056)."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

import pytest

from rqa_common import dates

pytestmark = pytest.mark.py39

TODAY = date(2026, 12, 6)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2020", "2020-12-31"),
        ("2021-03", "2021-03-31"),
        ("2024-02", "2024-02-29"),
        ("2021-03-15", "2021-03-15"),
        ("2026", "2026-12-06"),  # year end after today -> today
        ("2026-12", "2026-12-06"),
        ("2027", "2027-01-01"),  # future year -> its first day
        ("2027-05", "2027-05-01"),
        ("2027-05-20", "2027-05-20"),  # a full date is taken as written
        ("2021-13", None),
        ("2021-02-30", None),
        ("21-03", None),
        ("last year", None),
    ],
)
def test_complete_as_of(value: str, expected: Optional[str]) -> None:
    got = dates.complete_as_of(value, TODAY)
    assert (got.isoformat() if got else None) == expected


def test_priority_request_question_memory_default() -> None:
    r = dates.resolve_as_of("2024-01-01", "2020", "2019", today=TODAY)
    assert (r.as_of, r.source) == ("2024-01-01", "request")
    q = dates.resolve_as_of(None, "2020", "2019", today=TODAY)
    assert (q.as_of, q.source) == ("2020-12-31", "question")
    m = dates.resolve_as_of(None, None, "2019-06", today=TODAY)
    assert (m.as_of, m.source) == ("2019-06-30", "memory")
    d = dates.resolve_as_of(None, None, None, today=TODAY)
    assert (d.as_of, d.source) == ("2026-12-06", "default")
    assert set(dates.AS_OF_SOURCES) == {"request", "question", "memory", "default"}


def test_bad_values_are_skipped_not_guessed() -> None:
    # a partial request value is not accepted (the web sends YYYY-MM-DD only)
    r = dates.resolve_as_of("2024", "nonsense", None, today=TODAY)
    assert (r.as_of, r.source) == ("2026-12-06", "default")
    r2 = dates.resolve_as_of("2024-02-31", "2023", None, today=TODAY)
    assert (r2.as_of, r2.source) == ("2023-12-31", "question")


def test_today_kst_crosses_midnight() -> None:
    late_utc = datetime(2026, 12, 5, 16, 30, tzinfo=timezone.utc)  # 01:30 KST on the 6th
    assert dates.today_kst(late_utc) == date(2026, 12, 6)
    assert dates.today_kst(datetime(2026, 12, 5, 10, 0)) == date(2026, 12, 5)  # naive = UTC
    assert isinstance(dates.today_kst(), date)


@pytest.mark.parametrize(
    ("text", "has"),
    [
        ("2020년엔 어떻게 규정했나?", True),
        ("as of 2021-03-01", True),
        ("현행 기준 보관 기간은?", False),
        ("제12조 개정 전 내용", False),
        ("12345번 문서", False),
    ],
)
def test_has_date_expression(text: str, has: bool) -> None:
    assert dates.has_date_expression(text) is has

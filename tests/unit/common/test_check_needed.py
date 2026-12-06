"""rqa_common.enums.pick_check_needed / check_codes (D-038, 06-collect-dates.md 10.5)."""

from __future__ import annotations

import pytest

from rqa_common import enums
from rqa_common.enums import CHECK_NEEDED_PRIORITY, CheckNeeded, check_codes, pick_check_needed
from rqa_common.errors import InvalidError

pytestmark = pytest.mark.py39


def test_priority_covers_every_code_once() -> None:
    assert sorted(CHECK_NEEDED_PRIORITY) == sorted(enums.values(CheckNeeded))
    assert CHECK_NEEDED_PRIORITY[0] == "crawl_suspect"
    assert CHECK_NEEDED_PRIORITY[-1] == "unsure"


@pytest.mark.parametrize("n", range(len(CHECK_NEEDED_PRIORITY)))
def test_each_step_beats_every_later_code(n: int) -> None:
    codes = list(CHECK_NEEDED_PRIORITY[n:])
    assert pick_check_needed(reversed(codes)) == CHECK_NEEDED_PRIORITY[n]


def test_empty_and_blank_give_no_code() -> None:
    assert pick_check_needed([]) == ""
    assert pick_check_needed(["", ""]) == ""
    assert check_codes([]) == []


def test_check_codes_dedupes_in_priority_order() -> None:
    codes = ["pattern_missing", "list_page", "pattern_missing", ""]
    assert check_codes(codes) == ["list_page", "pattern_missing"]
    assert pick_check_needed(codes) == "list_page"


def test_unknown_code_is_an_error() -> None:
    with pytest.raises(InvalidError, match="no_such_code"):
        pick_check_needed(["list_page", "no_such_code"])
    with pytest.raises(InvalidError):
        check_codes(["typo"])

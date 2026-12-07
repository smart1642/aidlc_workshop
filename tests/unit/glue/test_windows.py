"""glue/windows.py: version and clause windows (07-parse-ingest-kb.md 10, 08-graph.md 10)."""

from __future__ import annotations

import pytest

from glue import windows as W
from rqa_common.errors import InvalidError

pytestmark = pytest.mark.py39


def V(vid: str, basis: str = "effective", status: str = "final", **kw: str) -> W.VersionIn:
    return W.VersionIn(version_id=vid, version_basis=basis, doc_status=status, **kw)


def test_start_prefers_effective_then_issue_then_version_date() -> None:
    both = V("2026-03-01", effective_at="2026-03-01", published_at="2026-01-02")
    assert W.version_start(both) == (20260301, "effective")
    issued = V("2026-03-01", "issue", published_at="2026-01-02")
    assert W.version_start(issued) == (20260102, "issue")
    assert W.version_start(V("2026-03-01", "label")) == (20260301, "label")
    # the collection date is never a start (D-043)
    assert W.version_start(V("2026-12-07", "collection")) == (W.VALID_FROM_UNKNOWN, None)
    with pytest.raises(InvalidError):
        W.version_start(V("2026-03-01", "guessed"))


def test_windows_follow_version_order_not_arrival_order() -> None:
    wins = W.version_windows(
        [V("2026-01-01"), V("2024-01-01"), V("2025-01-01", "issue", published_at="2025-01-01")]
    )
    assert [wins[v].valid_from for v in W.final_order(wins)] == [20240101, 20250101, 20260101]
    assert wins["2024-01-01"].valid_to == 20250101
    assert wins["2025-01-01"].valid_to == 20260101
    assert wins["2026-01-01"].valid_to == W.VALID_TO_OPEN
    assert wins["2026-01-01"].window_state == "open"
    assert wins["2024-01-01"].window_state == "closed"


def test_r_numbers_sort_numerically() -> None:
    assert W.version_sort_key("2026-01-01.r10") > W.version_sort_key("2026-01-01.r9")
    assert W.version_sort_key("2026-01-01") < W.version_sort_key("2026-01-01.r2")
    wins = W.version_windows([V("2026-01-01.r2"), V("2026-01-01")])
    assert W.final_order(wins) == ["2026-01-01", "2026-01-01.r2"]
    # same date: the older one gets an empty window, nothing overlaps
    assert wins["2026-01-01"].valid_to == wins["2026-01-01"].valid_from


def test_collection_version_is_open_no_start_and_ends_the_previous_one() -> None:
    wins = W.version_windows([V("2025-01-01"), V("2026-12-07", "collection")])
    cur = wins["2026-12-07"]
    assert cur.valid_from == W.VALID_FROM_UNKNOWN
    assert cur.window_state == "open_no_start"
    assert cur.valid_from_basis is None
    assert cur.order_from == 20261207
    assert wins["2025-01-01"].valid_to == 20261207


def test_repeal_closes_the_last_version_and_keeps_it_final() -> None:
    wins = W.version_windows([V("2024-01-01"), V("2025-01-01", repealed_date="2026-05-01")])
    assert wins["2025-01-01"].valid_to == 20260501
    assert wins["2025-01-01"].window_state == "closed"
    assert wins["2024-01-01"].valid_to == 20250101


def test_drafts_stay_outside_the_order() -> None:
    wins = W.version_windows(
        [V("2025-01-01"), V("2026-02-01", "issue", "draft", published_at="2026-02-01")]
    )
    d = wins["2026-02-01"]
    assert (d.window_state, d.valid_from, d.valid_to, d.final_rank) == (
        "draft",
        20260201,
        W.VALID_TO_OPEN,
        None,
    )
    assert wins["2025-01-01"].valid_to == W.VALID_TO_OPEN  # the draft does not close it
    undated = W.version_windows([V("2026-02-01", "collection", "draft")])["2026-02-01"]
    assert undated.valid_from == W.VALID_FROM_UNKNOWN


def test_bad_version_lists_raise() -> None:
    with pytest.raises(InvalidError):
        W.version_windows([V("2025-01-01"), V("2025-01-01")])
    with pytest.raises(InvalidError):
        W.version_windows([V("2025-01-01", status="invalid")])


def test_clause_window_follows_the_late_clause() -> None:
    wins = W.version_windows([V("2025-01-01"), V("2026-03-01")])
    cl = [
        W.ClauseIn("MFDS/D/제1조", "2025-01-01"),
        W.ClauseIn("MFDS/D/제2조", "2025-01-01"),
        W.ClauseIn("MFDS/D/제1조", "2026-03-01"),
        W.ClauseIn("MFDS/D/제2조", "2026-03-01", effective_override="2026-09-01"),
    ]
    cw = W.clause_windows(wins, cl)
    assert cw[("MFDS/D/제1조", "2025-01-01")].valid_to == 20260301
    # the old article 2 lives until the new one starts: no gap, no overlap (GR-02)
    assert cw[("MFDS/D/제2조", "2025-01-01")].valid_to == 20260901
    new2 = cw[("MFDS/D/제2조", "2026-03-01")]
    assert (new2.valid_from, new2.valid_to, new2.empty) == (20260901, W.VALID_TO_OPEN, False)


def test_clause_missing_in_the_next_version_closes_at_that_version() -> None:
    wins = W.version_windows([V("2024-01-01"), V("2025-01-01"), V("2026-01-01")])
    cl = [
        W.ClauseIn("MFDS/D/제3조", "2024-01-01"),
        W.ClauseIn("MFDS/D/제1조", "2025-01-01"),
        W.ClauseIn("MFDS/D/제3조", "2026-01-01"),
    ]
    cw = W.clause_windows(wins, cl)
    assert cw[("MFDS/D/제3조", "2024-01-01")].valid_to == 20250101
    assert cw[("MFDS/D/제3조", "2026-01-01")].valid_to == W.VALID_TO_OPEN


def test_override_after_the_next_version_gives_an_empty_window() -> None:
    wins = W.version_windows([V("2025-01-01"), V("2026-01-01"), V("2026-06-01")])
    cl = [
        W.ClauseIn("MFDS/D/제1조", "2025-01-01"),
        W.ClauseIn("MFDS/D/제1조", "2026-01-01", effective_override="2026-09-01"),
        W.ClauseIn("MFDS/D/제1조", "2026-06-01"),
    ]
    cw = W.clause_windows(wins, cl)
    assert cw[("MFDS/D/제1조", "2026-01-01")].empty
    assert cw[("MFDS/D/제1조", "2025-01-01")].valid_to == 20260601  # no hole before v3


def test_clause_of_unknown_version_raises() -> None:
    with pytest.raises(InvalidError):
        W.clause_windows({}, [W.ClauseIn("MFDS/D/제1조", "2025-01-01")])


def test_same_day_rn_versions_are_same_date_review() -> None:
    wins = W.version_windows(
        [
            V("2025-01-01"),
            V("2026-01-01", effective_at="2026-01-01"),
            V("2026-01-01.r2", effective_at="2026-01-01"),
        ]
    )
    assert wins["2026-01-01"].window_state == "same_date_review"
    assert wins["2026-01-01.r2"].window_state == "same_date_review"
    assert wins["2025-01-01"].window_state == "closed"
    # the windows themselves are kept (invariants), only the state changes
    assert wins["2026-01-01.r2"].valid_to == W.VALID_TO_OPEN
    assert W.window_reviews(wins) == [("same_date_review", ["2026-01-01", "2026-01-01.r2"])]


def test_date_order_against_version_order_is_conflict() -> None:
    # issued later (version date 2026-02-01) but effective before the older version
    wins = W.version_windows(
        [
            V("2024-01-01"),
            V("2026-01-01", effective_at="2026-06-01"),
            V("2026-02-01", effective_at="2026-03-01"),
        ]
    )
    assert W.final_order(wins) == ["2024-01-01", "2026-02-01", "2026-01-01"]
    assert wins["2026-01-01"].window_state == "conflict"
    assert wins["2026-02-01"].window_state == "conflict"
    assert wins["2024-01-01"].window_state == "closed"
    assert W.window_reviews(wins) == [("conflict", ["2026-01-01", "2026-02-01"])]


def test_ordered_versions_and_drafts_raise_no_review() -> None:
    wins = W.version_windows(
        [
            V("2024-01-01"),
            V("2025-01-01"),
            V("2026-05-01", status="draft", published_at="2026-05-01"),
        ]
    )
    assert W.window_reviews(wins) == []
    assert wins["2026-05-01"].window_state == "draft"
    assert W.mark_review_states({}) == {}

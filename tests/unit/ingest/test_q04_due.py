"""Q04 `cycle` and `rate_limit.per_run_max` (06-collect-dates.md 14.1): documents not fetched in
a run still get a result row (UNCHANGED, reason not_due / deferred) copying the previous one."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ingest.collect import due
from ingest.collect.core import R

NOW = datetime(2026, 12, 10, 18, tzinfo=UTC)  # 2026-12-11 03:00 KST


@pytest.mark.parametrize(
    ("cycle", "last", "expected"),
    [
        ("weekly", "2026-12-05T01:00:00Z", False),  # 6 KST days
        ("weekly", "2026-12-04T01:00:00Z", True),  # 7 KST days
        ("daily", "2026-12-10T14:00:00Z", True),  # 23:00 KST on the 10th -> the 11th is a new day
        ("daily", "2026-12-10T16:00:00Z", False),  # 01:00 KST on the 11th, same KST day
        ("monthly", "2026-11-12T00:00:00Z", False),
        ("monthly", "2026-11-11T00:00:00Z", True),
        (None, "2026-12-10T16:00:00Z", True),  # no cycle: every run
        ("weekly", "", True),  # never checked
        ("weekly", "not a date", True),
        ("weekly", "2026-12-10T16:00:00", True),  # no zone: not trusted, fetch
        ("yearly", "2026-12-10T16:00:00Z", True),  # unknown value (the schema refuses it)
    ],
)
def test_is_due(cycle: str | None, last: str, expected: bool) -> None:
    assert due.is_due(cycle, last, NOW) is expected


def _items(n: int) -> list[dict[str, str]]:
    return [{"source": "FDA", "doc_id": "D" + str(i), "site_code": "S" + str(i)} for i in range(n)]


def test_mark_not_due_only_for_scheduled_runs() -> None:
    checked = {"D0": "2026-12-09T00:00:00Z", "D1": "2026-12-01T00:00:00Z"}

    def doc(i: dict[str, str]) -> dict[str, str]:
        return {"last_checked_at": checked.get(i["doc_id"], "")}

    items = _items(3)
    due.mark(items, {"cycle": "weekly"}, doc, trigger="schedule", now=NOW)
    assert [i.get("skip") for i in items] == [R.NOT_DUE, None, None]
    manual = _items(3)
    due.mark(manual, {"cycle": "weekly"}, doc, trigger="manual", now=NOW)
    assert [i.get("skip") for i in manual] == [None, None, None]


def test_per_run_max_defers_the_recently_checked_and_keeps_skips() -> None:
    checked = {"D0": "2026-12-09T00:00:00Z", "D1": "2026-12-01T00:00:00Z"}
    items = _items(4)
    items[3]["skip"] = R.MANUAL_REQUIRED
    due.mark(
        items,
        {"rate_limit": {"per_run_max": 2}},
        lambda i: {"last_checked_at": checked.get(i["doc_id"], "")},
        trigger="manual",
        now=NOW,
    )
    # D2 never checked, then D1 (older) are fetched; D0 waits; D3 keeps its own skip
    assert [i.get("skip") for i in items] == [R.DEFERRED, None, None, R.MANUAL_REQUIRED]


def test_nothing_to_do_reads_no_registry() -> None:
    def boom(i: object) -> None:
        raise AssertionError("registry read")

    items = _items(2)
    due.mark(items, {}, boom, trigger="schedule", now=NOW)  # no cycle, no cap
    due.mark(items, {"cycle": "weekly"}, boom, trigger="manual", now=NOW)
    assert all("skip" not in i for i in items)


# --- end to end on moto (discover -> download -> finalize) ---------------------------------------

pytest.importorskip("moto")

from ingest.collect.handlers.deps import Deps  # noqa: E402
from tests.unit.ingest import fake_cfg as f  # noqa: E402
from tests.unit.ingest.flow import DAY1, run_all  # noqa: E402

PLAIN = "https://" + f.HOST + "/plain.pdf"
ROWS = [f.ROWS[0], f.ROWS[1], f.ROWS[4]]  # plain pdf, linked page, list page


def _calls(deps: Deps) -> list[str]:
    return deps.transport.urls()  # type: ignore[attr-defined,no-any-return]


def test_scheduled_run_copies_rows_that_are_not_due(deps: Deps) -> None:
    deps.cfg = f.cfg(cycle="weekly")
    run_all(deps, "collect-2026-12-04", ROWS)
    pk = "DOC#FDA#PUB-FDA-001"
    first = deps.store.registry.get(pk, "RES#collect-2026-12-04#PUB-FDA-001")
    doc_before = deps.store.registry.get(pk, "DOC")
    assert first is not None
    assert doc_before is not None
    deps.transport.calls.clear()  # type: ignore[attr-defined]
    deps.clock.moment = DAY1 + timedelta(days=1)  # type: ignore[attr-defined]
    _, results, fin = run_all(deps, "collect-2026-12-05", ROWS, trigger="schedule")
    assert {k: (v["status"], v["reason"]) for k, v in results.items()} == {
        "PUB-FDA-001": ("UNCHANGED", "not_due"),
        "PUB-FDA-002": ("UNCHANGED", "not_due"),
        "PUB-FDA-005": ("UNCHANGED", "not_due"),
    }
    assert not [u for u in _calls(deps) if not u.endswith("/robots.txt")]
    res = deps.store.registry.get(pk, "RES#collect-2026-12-05#PUB-FDA-001")
    assert res is not None
    assert res["linked_sk"] == first["linked_sk"]
    assert res["effective_date"] == first["effective_date"]
    assert res["source_url"] == first["source_url"]
    doc_after = deps.store.registry.get(pk, "DOC")
    assert doc_after is not None
    assert doc_after["last_checked_at"] == doc_before["last_checked_at"]
    assert doc_after["last_run_id"] == "collect-2026-12-05"
    assert fin["counts"]["unchanged"] == 3
    assert fin["n_items"] == 0
    # a week later the same documents are due again
    deps.clock.moment = DAY1 + timedelta(days=7)  # type: ignore[attr-defined]
    _, results, _ = run_all(deps, "collect-2026-12-11", ROWS, trigger="schedule")
    assert {v["reason"] for v in results.values()} <= {"", "not_modified"}
    assert PLAIN in _calls(deps)


def test_per_run_max_defers_then_the_next_run_takes_them(deps: Deps) -> None:
    deps.cfg = f.cfg(rate_limit={"min_interval_s": 1.5, "per_run_max": 1})
    _, results, _ = run_all(deps, "collect-2026-12-04", ROWS)
    reasons = {k: v["reason"] for k, v in results.items()}
    assert sorted(reasons.values()) == ["", "deferred", "deferred"]
    fetched = next(k for k, v in reasons.items() if v == "")
    later = sorted(k for k, v in reasons.items() if v == "deferred")
    deferred = results[later[0]]
    assert deferred["status"] == "UNCHANGED"
    assert deferred["version_id_provisional"] is None
    doc = deps.store.registry.get("DOC#FDA#" + deferred["doc_id"], "DOC")
    assert doc is not None
    assert doc["last_checked_at"] == ""  # never checked: first in line next time
    deps.clock.moment = DAY1 + timedelta(days=1)  # type: ignore[attr-defined]
    _, results, _ = run_all(deps, "collect-2026-12-05", ROWS)
    assert results[later[0]]["reason"] == ""
    assert results[fetched]["reason"] == "deferred"

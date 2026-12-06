"""CL-16 (Q18): collect EMF metrics per source (06-collect-dates.md 14.6)."""

from __future__ import annotations

import io
import json
from typing import Any

import pytest

from ingest.collect import metrics
from rqa_common.logging import RqaLogger

ITEMS = [
    {"source": "FDA", "site_code": "A"},
    {"source": "FDA", "site_code": "B"},
    {"source": "FDA", "site_code": "C"},
    {"source": "LAW", "site_code": "D"},
    {"source": "ICH", "site_code": "E"},
]
RESULTS = [
    {"source": "FDA", "site_code": "A", "status": "NEW", "ai_assisted": True},
    {"source": "FDA", "site_code": "B", "status": "UNCHANGED"},
    {"source": "FDA", "site_code": "C", "status": "NOT_FOUND"},
    {"source": "FDA", "site_code": "A2", "status": "NEW", "dup_of": "A"},
    {"source": "LAW", "site_code": "D", "status": "ERROR"},
]


def _lines(stream: io.StringIO) -> list[dict[str, Any]]:
    return [json.loads(x) for x in stream.getvalue().splitlines()]


def test_per_source_counts_every_input_source() -> None:
    counts = metrics.per_source(ITEMS, RESULTS)
    assert sorted(counts) == ["FDA", "ICH", "LAW"]
    assert counts["FDA"] == {
        "discovered": 3,
        "new": 1,  # the dup copy is not counted twice
        "changed": 0,
        "unchanged": 1,
        "failed": 1,
        "quarantined": 0,
        "blocked": 0,
        "ai_assisted": 1,
    }
    assert counts["LAW"]["failed"] == 1
    assert counts["ICH"] == dict.fromkeys(metrics.METRICS, 0) | {"discovered": 1}


def test_emit_writes_one_emf_line_per_source() -> None:
    out = io.StringIO()
    n = metrics.emit(ITEMS, RESULTS, run_id="collect-2026-12-04", log=RqaLogger("t", stream=out))
    assert n == 3
    lines = _lines(out)
    assert [x["source"] for x in lines] == ["FDA", "ICH", "LAW"]
    for line in lines:
        (block,) = line["_aws"]["CloudWatchMetrics"]
        assert block["Namespace"] == "RQA"
        assert block["Dimensions"] == [["source"]]
        assert [m["Name"] for m in block["Metrics"]] == list(metrics.METRICS)
        assert line["run_id"] == "collect-2026-12-04"
    assert lines[0]["new"] == 1.0


def test_no_rows_no_lines_and_failures_never_raise() -> None:
    out = io.StringIO()
    assert metrics.emit([], [], run_id="r", log=RqaLogger("t", stream=out)) == 0
    assert out.getvalue() == ""
    out = io.StringIO()
    # a broken item (no source) is logged as a warning, the run goes on
    assert metrics.emit([{"x": 1}], [], run_id="r", log=RqaLogger("t", stream=out)) == 0
    (line,) = _lines(out)
    assert line["event"] == "collect_metrics_failed"
    assert line["level"] == "WARN"


def test_unknown_status_and_missing_source() -> None:
    counts = metrics.per_source([], [{"status": "WEIRD"}, {"status": "BLOCKED"}])
    assert counts == {"unknown": dict.fromkeys(metrics.METRICS, 0) | {"blocked": 1}}


def test_finalize_emits_the_metrics(deps: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from ingest.collect.handlers import finalize
    from ingest.collect.handlers import targets as targets_handler
    from tests.unit.ingest.flow import put_input

    run = "collect-2026-12-04"
    seen: list[tuple[int, int]] = []
    monkeypatch.setattr(
        finalize.collect_metrics,
        "emit",
        lambda items, results, run_id: seen.append((len(items), len(results))) or 1,
    )
    out = targets_handler.run(
        {"run_id": run, "trigger": "manual", "input_csv": put_input(deps, run)}, deps
    )
    fin = finalize.run({"targets_key": out["targets_key"], "discovered": []}, deps)
    assert fin["counts"]["partial"] is True  # nothing discovered: every row missing
    ((n_items, n_results),) = seen
    assert n_items == fin["counts"]["discovered"]
    assert n_results >= n_items  # every input row has a result row (missing ones filled)

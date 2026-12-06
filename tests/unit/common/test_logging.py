"""rqa_common.logging: JSON lines, EMF, context propagation (D-026), masking."""

from __future__ import annotations

import io
import json
from typing import Any

import pytest

from rqa_common import logging

pytestmark = pytest.mark.py39


def _lines(stream: io.StringIO) -> list[dict[str, Any]]:
    return [json.loads(line) for line in stream.getvalue().splitlines()]


def test_event_has_required_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RQA_ENV", "dev")
    monkeypatch.setenv("RQA_GIT_SHA", "abc1234")
    stream = io.StringIO()
    log = logging.RqaLogger("collect.download", stream=stream).bind(run_id="collect-2026-12-10")
    log.event("doc_done", source="MFDS", ms=12)
    (line,) = _lines(stream)
    assert {k: line[k] for k in ("level", "app", "component", "env", "event", "git_sha")} == {
        "level": "INFO",
        "app": "rqa",
        "component": "collect.download",
        "env": "dev",
        "event": "doc_done",
        "git_sha": "abc1234",
    }
    assert line["run_id"] == "collect-2026-12-10"
    assert line["ts"].endswith("Z")
    assert (line["source"], line["ms"]) == ("MFDS", 12)


def test_event_level_is_checked() -> None:
    stream = io.StringIO()
    log = logging.RqaLogger("parse", stream=stream)
    log.event("x", level="warn")
    assert _lines(stream)[0]["level"] == "WARN"
    with pytest.raises(ValueError, match="level"):
        log.event("x", level="DEBUG")


def test_context_is_added_and_restored() -> None:
    stream = io.StringIO()
    log = logging.RqaLogger("agent", stream=stream)
    with logging.log_context(query_id="q1", trace_id="00-abc-01") as ctx:
        assert ctx == {"query_id": "q1", "trace_id": "00-abc-01"}
        with logging.log_context(request_id="r1"):
            log.event("tool_call", tool="search_clauses")
        log.event("request_done")
    log.event("after")
    first, second, third = _lines(stream)
    assert (first["query_id"], first["request_id"]) == ("q1", "r1")
    assert second["query_id"] == "q1"
    assert "request_id" not in second
    assert "query_id" not in third
    assert logging.current_context() == {}


def test_secret_fields_are_masked() -> None:
    stream = io.StringIO()
    log = logging.RqaLogger("web.api", stream=stream)
    log.event(
        "request_done",
        Authorization="Bearer abc",
        access_token="t",
        db_password="p",
        tokens_in=10,
        tokens={"in": 1, "out": 2},
    )
    (line,) = _lines(stream)
    assert line["Authorization"] == line["access_token"] == line["db_password"] == "***"
    assert line["tokens_in"] == 10
    assert line["tokens"] == {"in": 1, "out": 2}


def test_metrics_writes_emf() -> None:
    stream = io.StringIO()
    logging.RqaLogger("collect.download", stream=stream).metrics(
        {"discovered": 3, "failed": 1}, dimensions={"source": "MFDS"}
    )
    (line,) = _lines(stream)
    emf = line["_aws"]["CloudWatchMetrics"][0]
    assert emf["Namespace"] == "RQA"
    assert emf["Dimensions"] == [["source"]]
    assert [m["Name"] for m in emf["Metrics"]] == ["discovered", "failed"]
    assert (line["source"], line["discovered"], line["failed"]) == ("MFDS", 3.0, 1.0)
    with pytest.raises(ValueError, match="empty"):
        logging.RqaLogger("x", stream=stream).metrics({}, dimensions={})


@pytest.mark.parametrize(
    ("url", "masked"),
    [
        (
            "https://www.law.go.kr/DRF/lawService.do?OC=secretvalue&target=law&ID=1",
            "https://www.law.go.kr/DRF/lawService.do?OC=***&target=law&ID=1",
        ),
        (
            "https://example.org/a?serviceKey=k1&page=2",
            "https://example.org/a?serviceKey=***&page=2",
        ),
        ("https://example.org/a?token=", "https://example.org/a?token=***"),
        ("https://example.org/plain", "https://example.org/plain"),
    ],
)
def test_mask_url(url: str, masked: str) -> None:
    assert logging.mask_url(url) == masked


def test_get_logger_writes_to_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    logging.get_logger("glue.load").event("start")
    assert json.loads(capsys.readouterr().out)["component"] == "glue.load"

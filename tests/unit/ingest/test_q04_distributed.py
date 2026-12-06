"""Q04 (06-collect-dates.md 14.1): the Download Distributed Map's ResultWriter output read by
finalize, the source list for its ItemReader, and the Scheduler hand-off to `collect-YYYY-MM-DD`."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from ingest.collect import mapresult
from ingest.collect.handlers import discover, download, finalize
from ingest.collect.handlers import targets as targets_handler
from ingest.collect.handlers.deps import Deps
from ingest.collect.targets import rows_csv
from rqa_common.errors import InvalidError
from tests.unit.ingest import fake_cfg as f
from tests.unit.ingest.flow import put_input

RUN = "collect-2026-12-04"
PREFIX = "staging/crawl/run_id=" + RUN + "/"
MAP_RUN = PREFIX + "0f1e2d3c-map-run/"


def _put(deps: Deps, key: str, data: Any) -> None:
    deps.store.objects.put(key, json.dumps(data).encode(), content_type="application/json")


def _write_map_result(
    deps: Deps, succeeded: list[dict[str, Any]], failed: list[dict[str, Any]]
) -> dict[str, str]:
    """The ResultWriter layout: {Prefix}/{map run}/manifest.json + one file per status."""
    files: dict[str, list[dict[str, Any]]] = {"FAILED": [], "PENDING": [], "SUCCEEDED": []}
    for status, children in (("SUCCEEDED", succeeded), ("FAILED", failed)):
        if children:
            key = MAP_RUN + status + "_0.json"
            _put(deps, key, children)
            files[status].append({"Key": key, "Size": 1})
    manifest = MAP_RUN + "manifest.json"
    _put(deps, manifest, {"DestinationBucket": "b", "MapRunArn": "x", "ResultFiles": files})
    return {"Bucket": "b", "Key": manifest}


def _child(output: Any = None, input_: Any = None, status: str = "SUCCEEDED") -> dict[str, Any]:
    c: dict[str, Any] = {"Name": "c", "Status": status}
    if output is not None:
        c["Output"] = json.dumps(output)
    if input_ is not None:
        c["Input"] = json.dumps(input_)
    return c


def test_targets_writes_the_source_list_for_the_item_reader(deps: Deps) -> None:
    out = targets_handler.run(
        {"run_id": RUN, "trigger": "manual", "input_csv": put_input(deps, RUN)}, deps
    )
    assert out["sources_key"] == PREFIX + "sources.json"
    listed = deps.store.get_json(out["sources_key"])
    assert listed == out["sources"]
    assert {s["source"] for s in listed} == {"FDA", "LAW"}
    assert all(s["targets_key"] == out["targets_key"] and s["run_id"] == RUN for s in listed)


def test_finalize_reads_the_result_writer_output(deps: Deps) -> None:
    out = targets_handler.run(
        {"run_id": RUN, "trigger": "manual", "input_csv": put_input(deps, RUN)}, deps
    )
    fda_src = next(s for s in out["sources"] if s["source"] == "FDA")
    law_src = next(s for s in out["sources"] if s["source"] == "LAW")
    fda = discover.run(fda_src, deps)
    results = [download.run(i, deps) for i in fda["items"]]
    details = _write_map_result(
        deps,
        succeeded=[_child({"source": "FDA", "status": "OK", "results": results}, fda_src)],
        failed=[_child(input_=law_src, status="FAILED")],  # no output: rows missing_result
    )
    fin = finalize.run({"targets_key": out["targets_key"], "map_result": details}, deps)
    c = fin["counts"]
    assert c["partial"] is True
    n_law = sum(1 for r in f.ROWS if r["site_code"].startswith("PUB-LAW"))
    assert c["not_found"] == n_law
    assert fin["result_code"] == "OK"  # a lost child is not a FAILED discover
    summary = deps.store.get_json(fin["summary_key"])
    assert summary["reasons"]["missing_result"] == n_law
    assert any("Download child execution FAILED" in w and "LAW" in w for w in summary["warnings"])
    assert fin["n_items"] >= 1


def test_mapresult_skips_children_without_a_usable_output(deps: Deps) -> None:
    details = _write_map_result(
        deps,
        succeeded=[
            _child({"source": "FDA", "status": "OK", "results": []}),
            {"Name": "no output", "Status": "SUCCEEDED"},
            {"Name": "not json", "Status": "SUCCEEDED", "Output": "{"},
            _child({"status": "OK"}),  # no source
        ],
        failed=[
            _child(input_={"source": "LAW"}, status="FAILED"),
            _child(input_={"source": "LAW"}, status="FAILED"),  # retried child, same source
            {"Name": "no input", "Status": "FAILED"},
        ],
    )
    assert mapresult.read(deps.store.objects, details, RUN) == [
        {"source": "FDA", "status": "OK", "results": []}
    ]
    assert mapresult.failed_sources(deps.store.objects, details, RUN) == ["LAW"]


@pytest.mark.parametrize(
    "key",
    [
        "staging/crawl/run_id=collect-2026-12-05/x/manifest.json",  # another run
        "raw/FDA/manifest.json",
        PREFIX + "../../raw/manifest.json",
        "",
    ],
)
def test_mapresult_refuses_keys_outside_the_run(deps: Deps, key: str) -> None:
    with pytest.raises(InvalidError):
        mapresult.read(deps.store.objects, {"Bucket": "b", "Key": key}, RUN)


def test_mapresult_refuses_result_files_outside_the_run(deps: Deps) -> None:
    manifest = MAP_RUN + "manifest.json"
    _put(deps, manifest, {"ResultFiles": {"SUCCEEDED": [{"Key": "raw/x.json", "Size": 1}]}})
    with pytest.raises(InvalidError):
        mapresult.read(deps.store.objects, {"Key": manifest}, RUN)


@pytest.mark.parametrize(
    ("scheduled", "expected"),
    [
        ("2026-12-06T18:00:00Z", "collect-2026-12-07"),  # 03:00 KST next day
        ("2026-12-06T14:59:59Z", "collect-2026-12-06"),  # 23:59:59 KST
        ("2026-12-06T15:00:00+00:00", "collect-2026-12-07"),
        (None, "collect-2026-12-04"),  # no scheduled time: deps.now() (DAY1 10:00 KST)
    ],
)
def test_scheduled_start_hands_off_the_day_name(
    deps: Deps, scheduled: str | None, expected: str
) -> None:
    event: dict[str, Any] = {"trigger": "schedule"}
    if scheduled:
        event["scheduled_time"] = scheduled
    out = targets_handler.run(event, deps)
    assert out == {
        "handoff": {
            "run_id": expected,
            "input": {"run_id": expected, "trigger": "schedule", "start_ingest": True},
        }
    }
    # nothing is built or written for the hand-off start
    assert list(deps.store.objects.list("staging/")) == []


@pytest.mark.parametrize("bad", ["yesterday", "2026-12-06T18:00:00"])
def test_scheduled_time_must_be_an_aware_iso_time(deps: Deps, bad: str) -> None:
    with pytest.raises(InvalidError):
        targets_handler.run({"trigger": "schedule", "scheduled_time": bad}, deps)


def test_scheduled_run_reads_every_target_row(
    deps: Deps, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    csv_path = tmp_path / "targets_public.csv"
    csv_path.write_bytes(rows_csv(f.ROWS))
    monkeypatch.setattr(targets_handler, "bundle_path", lambda rel: csv_path)
    out = targets_handler.run({"run_id": RUN, "trigger": "schedule"}, deps)
    data = deps.store.get_json(out["targets_key"])
    assert data["trigger"] == "schedule"
    assert len(data["items"]) + len(data["dups"]) == len(f.ROWS)
    assert all(i["trigger"] == "schedule" for i in data["items"])


def test_scheduled_run_id_helper() -> None:
    now = datetime(2026, 12, 31, 15, tzinfo=UTC)
    assert targets_handler.scheduled_run_id(None, now) == "collect-2027-01-01"

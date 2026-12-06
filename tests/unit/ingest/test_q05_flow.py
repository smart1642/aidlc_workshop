"""Q05 Harness AI assist end to end on moto + the fake site (06-collect-dates.md 14.4, CL-14).

The state machine's branch is simulated here: a rule failure comes back from download with
`assist` (nothing recorded), the fake Harness answer goes to `$.harness` (or its failure to
`$.harness_error`) and download runs again. No model, no AWS, hosts under .example.test.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

pytest.importorskip("moto")

from ingest.collect.handlers import discover, download, finalize
from ingest.collect.handlers import targets as targets_handler
from ingest.collect.handlers.deps import Deps
from ingest.collect.store import check_contract
from tests.unit.ingest import fake_cfg as f
from tests.unit.ingest.docs import make_pdf, page
from tests.unit.ingest.flow import PDF_A, put_input

RUN1 = "collect-2026-12-04"
SITE = "PUB-FDA-002"  # FDA-LINKED: link_pattern /files/.*\.pdf$ on https://docs.../page
ROWS = [r for r in f.ROWS if r["site_code"] == SITE]
NEW_PDF = "https://" + f.HOST + "/files/new.pdf"
PAGE = "https://" + f.HOST + "/page"


def answer(**fields: Any) -> dict[str, Any]:
    """An `invokeHarness` output (Converse shape) whose text is the JSON of `fields`."""
    text = json.dumps(fields)
    return {
        "Output": {"Message": {"Role": "assistant", "Content": [{"Text": text}]}},
        "StopReason": "end_turn",
        "Usage": {"InputTokens": 1, "OutputTokens": 1, "TotalTokens": 2},
        "Metrics": {"LatencyMs": 5},
    }


FOUND = answer(status="found", url=NEW_PDF, page_url=PAGE, date="2026-11-30", note="ok")


def _map_result(deps: Deps, discovered: list[dict[str, Any]]) -> dict[str, str]:
    """The Download Distributed Map's ResultWriter layout (Q04, 06 14.1): one SUCCEEDED child per
    source whose `Output` is the JSON text of `SourceResults`; finalize reads it from S3."""
    prefix = "staging/crawl/run_id=" + RUN1 + "/map-run/"
    children = [
        {"Name": d["source"], "Status": "SUCCEEDED", "Output": json.dumps(d)} for d in discovered
    ]
    files = {
        "FAILED": [],
        "PENDING": [],
        "SUCCEEDED": [{"Key": prefix + "SUCCEEDED_0.json", "Size": 1}],
    }
    for key, data in (
        (prefix + "SUCCEEDED_0.json", children),
        (prefix + "manifest.json", {"ResultFiles": files}),
    ):
        deps.store.objects.put(key, json.dumps(data).encode(), content_type="application/json")
    return {"Bucket": "b", "Key": prefix + "manifest.json"}


def _run(
    deps: Deps,
    harness_out: Any = FOUND,
    *,
    rows: list[dict[str, str]] = ROWS,
    via_map: bool = False,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any], list[dict[str, Any]]]:
    """targets -> discover -> download [-> Harness -> download] -> finalize. Returns the
    results, the finalize output and the assist requests the state machine received. With
    `via_map` finalize reads the results the way the Q04 Distributed Map hands them over."""
    out = targets_handler.run(
        {"run_id": RUN1, "trigger": "manual", "input_csv": put_input(deps, RUN1, rows)}, deps
    )
    asks: list[dict[str, Any]] = []
    discovered, results = [], {}
    for src in out["sources"]:
        d = discover.run(src, deps)
        res = []
        for item in d["items"]:
            r = download.run(item, deps)
            if r.get("assist"):
                assert "status" not in r  # nothing recorded for the rule pass
                asks.append(r["assist"])
                json.dumps(r)  # the state stays JSON
                if isinstance(harness_out, Exception):  # the Task's Catch -> $.harness_error
                    r = {**r, "harness_error": {"Error": "States.Timeout", "Cause": "x"}}
                else:
                    r = {**r, "harness": harness_out}
                r = download.run(r, deps)
                assert not r.get("assist")  # asked only once
            res.append(r)
        results.update({r["site_code"]: r for r in res})
        discovered.append({"source": d["source"], "status": "OK", "results": res})
    if via_map:
        event: dict[str, Any] = {"map_result": _map_result(deps, discovered)}
    else:
        event = {"discovered": discovered}
    fin = finalize.run({"targets_key": out["targets_key"], **event}, deps)
    return results, fin, asks


@pytest.fixture
def on(deps: Deps) -> Deps:
    """Feature harness on; the linked page lost its PDF link (rule -> link_not_found)."""
    deps.harness = True
    t = deps.transport
    t.add(PAGE, page("<p>Guide moved</p><a href='/other'>Other</a>"), content_type="text/html")  # type: ignore[attr-defined]
    t.add(NEW_PDF, PDF_A, content_type="application/pdf")  # type: ignore[attr-defined]
    return deps


def _summary(deps: Deps, fin: dict[str, Any]) -> dict[str, Any]:
    return json.loads(deps.store.objects.get(fin["summary_key"]))


def test_assisted_body_is_recorded_as_harness_not_manual(on: Deps) -> None:
    results, fin, asks = _run(on)
    assert len(asks) == 1
    assert (asks[0]["status"], asks[0]["reason"]) == ("NOT_FOUND", "link_not_found")
    request = json.loads(asks[0]["prompt"])
    assert request["url"] == PAGE
    assert request["allowed_domains"] == [f.HOST, f.FILES]
    assert request["hints"] == {"link_pattern": "/files/.*\\.pdf$"}
    row = results[SITE]
    assert (row["status"], row["reason"], row["ai_assisted"]) == ("NEW", "", True)
    assert row["source_url"] == NEW_PDF
    assert row["ai_assist"]["rule_reason"] == "link_not_found"
    assert row["ai_assist"]["candidate"]["date"] == "2026-11-30"
    meta = json.loads(on.store.objects.get(row["meta_key"]))
    check_contract("raw_meta.schema.json", meta)
    assert meta["collector"]["stage"] == "harness"
    assert meta["ai_assisted"] is True
    assert meta["dates"]["effective_date"] != "2026-11-30"  # the candidate is never a date
    manifest = json.loads(on.store.objects.get(fin["manifest_key"]))
    (item,) = [i for i in manifest["items"] if i["doc_id"] == "FDA-LINKED"]
    assert item["ai_assisted"] is True
    summary = _summary(on, fin)
    assert summary["harness"]["tried"] == 1
    assert summary["harness"]["ok"] == 1
    assert summary["harness"]["rows"][0]["rule_reason"] == "link_not_found"
    assert summary["manual_rows"] == []
    md = on.store.objects.get(fin["summary_key"].replace(".json", ".md")).decode()
    assert "AI 보완 (Q05" in md


def test_harness_summary_through_the_result_writer(on: Deps) -> None:
    # Q04 hands the per-source results to finalize through ResultWriter files in S3: the assisted
    # row keeps `ai_assist` there and the run summary counts it the same way.
    results, fin, _ = _run(on, via_map=True)
    assert results[SITE]["ai_assisted"] is True
    summary = _summary(on, fin)
    assert (summary["harness"]["tried"], summary["harness"]["ok"]) == (1, 1)
    assert summary["harness"]["rows"][0]["rule_reason"] == "link_not_found"
    assert fin["counts"]["partial"] is False


def test_harness_failure_through_the_result_writer(on: Deps) -> None:
    _, fin, _ = _run(on, TimeoutError("x"), via_map=True)
    summary = _summary(on, fin)
    assert (summary["harness"]["tried"], summary["harness"]["failed"]) == (1, 1)
    assert summary["reasons"]["ai_assist_failed"] == 1


def test_feature_off_keeps_the_rule_result(deps: Deps) -> None:
    deps.transport.add(PAGE, page("<p>moved</p>"), content_type="text/html")  # type: ignore[attr-defined]
    results, fin, asks = _run(deps)
    assert asks == []
    row = results[SITE]
    assert (row["status"], row["reason"], row["ai_assisted"]) == (
        "NOT_FOUND",
        "link_not_found",
        False,
    )
    assert "ai_assist" not in row
    assert _summary(deps, fin)["harness"]["tried"] == 0


@pytest.mark.parametrize(
    ("harness_out", "status", "reason"),
    [
        (answer(status="not_found", note="no document"), "ERROR", "ai_assist_failed"),
        (answer(status="blocked", note="login wall"), "BLOCKED", "ai_assist_blocked"),
        ({"Output": {"Message": {"Content": [{"Text": "sorry"}]}}}, "ERROR", "ai_assist_failed"),
        (TimeoutError("harness"), "ERROR", "ai_assist_failed"),
        (answer(status="found", url="https://x.example.test/a.pdf"), "QUARANTINED", "domain"),
        (
            answer(status="found", url="https://" + f.HOST + "/private/a.pdf"),
            "BLOCKED",
            "robots_disallow",
        ),
        (
            answer(status="found", url="https://" + f.HOST + "/gone.pdf"),
            "ERROR",
            "ai_assist_failed",
        ),
        (
            answer(status="found", url="https://" + f.HOST + "/deny.pdf"),
            "BLOCKED",
            "ai_assist_blocked",
        ),
        (
            answer(status="found", url="https://" + f.HOST + "/sorry.pdf"),
            "BLOCKED",
            "ai_assist_blocked",
        ),
    ],
)
def test_assist_outcomes(on: Deps, harness_out: Any, status: str, reason: str) -> None:
    on.transport.add("https://" + f.HOST + "/deny.pdf", b"no", status=403)  # type: ignore[attr-defined]
    on.transport.add(  # type: ignore[attr-defined]
        "https://" + f.HOST + "/sorry.pdf", page("Access Denied"), content_type="text/html"
    )
    results, fin, asks = _run(on, harness_out)
    assert len(asks) == 1
    row = results[SITE]
    assert (row["status"], row["reason"], row["ai_assisted"]) == (status, reason, True)
    assert row["s3_key"] is None
    summary = _summary(on, fin)
    assert summary["harness"]["tried"] == 1
    assert summary["harness"]["ok"] == 0
    if reason == "ai_assist_blocked":
        assert any("AI assist stopped" in w for w in summary["warnings"])


def test_harness_body_still_goes_through_the_file_checks(on: Deps) -> None:
    on.transport.add(NEW_PDF, b"%PDF-1.4 tiny", content_type="application/pdf")  # type: ignore[attr-defined]
    results, _, _ = _run(on)
    row = results[SITE]
    assert row["status"] == "QUARANTINED"
    assert row["ai_assisted"] is True


def test_changed_body_found_by_harness_is_a_new_version(on: Deps) -> None:
    _run(on)
    on.transport.add(
        NEW_PDF,
        make_pdf([["Revised fake guide text, second edition." * 4]]),
        content_type="application/pdf",
    )  # type: ignore[attr-defined]
    results, _, _ = _run(on)
    assert results[SITE]["status"] == "CHANGED"


def test_rule_failures_the_harness_does_not_touch(on: Deps) -> None:
    on.transport.add(PAGE, b"no", status=403)  # type: ignore[attr-defined]
    results, _, asks = _run(on)
    assert asks == []
    assert (results[SITE]["status"], results[SITE]["reason"]) == ("BLOCKED", "http_403")
    assert results[SITE]["ai_assisted"] is False


@pytest.mark.parametrize(("value", "expected"), [("on", True), ("off", False), (None, False)])
def test_from_env_reads_the_harness_switch(
    deps: Deps, monkeypatch: pytest.MonkeyPatch, value: str | None, expected: bool
) -> None:
    from ingest.collect.handlers import deps as deps_module

    monkeypatch.setenv("RQA_RUNTIME_PROFILE", "aws")
    monkeypatch.setenv("RQA_COLLECTOR_CONTACT", "ops@example.test")
    if value is None:
        monkeypatch.delenv("RQA_COLLECT_HARNESS", raising=False)
    else:
        monkeypatch.setenv("RQA_COLLECT_HARNESS", value)
    built = deps_module.from_env()
    assert built.harness is expected
    assert built.context(RUN1, "manual", "FDA").harness is expected

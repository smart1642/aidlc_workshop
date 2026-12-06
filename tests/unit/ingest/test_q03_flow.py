"""Q03 browser branch end to end on moto + the fake site (06-collect-dates.md 14.3, CL-13).

The state machine's branch is simulated here: a browser row goes to the browser handler (fake
port, no Chromium) and its output to `$.rendered`, then to download; a short http HTML body comes
back as `render_again`, is rendered and downloaded again. Hosts are under .example.test.
"""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest

pytest.importorskip("moto")

from ingest.collect.browser.render import BrowserFailure, RenderedPage
from ingest.collect.config import validate
from ingest.collect.handlers import browser as browser_handler
from ingest.collect.handlers import discover, download, finalize
from ingest.collect.handlers import targets as targets_handler
from ingest.collect.handlers.deps import Deps
from ingest.collect.store import check_contract
from rqa_common.logging import get_logger
from tests.unit.ingest import fake_cfg as f
from tests.unit.ingest.docs import LONG_EN, page
from tests.unit.ingest.fake_browser import FakePort
from tests.unit.ingest.flow import DAY2, put_input

RUN1, RUN2 = "collect-2026-12-04", "collect-2026-12-04-2"
NOLINK, WAIT = "link_not_found", "browser_wait_timeout"
JS = "https://" + f.HOST + "/js"
APP = "https://" + f.HOST + "/app"
LINKED = "<h1>Guide</h1><a href='/files/old.pdf'>Old</a><a href='/files/g.pdf'>Download PDF</a>"
LONG_PAGE = page("<main><h1>Fake guidance</h1><p>" + LONG_EN * 3 + "</p></main>").decode()


def _cfg(fetch: dict[str, Any], **doc: Any) -> Any:
    data = copy.deepcopy(f.BASE)
    row = next(d for d in data["docs"] if d["doc_id"] == "FDA-BROWSER")
    row["fetch"] = {"browser": True, **fetch}
    row.update(doc)
    data["docs"].append(
        {"doc_id": "FDA-APP", "source": "FDA", "site_code": "PUB-FDA-008", "formats": ["html"]}
    )
    return validate(data)


ROWS = [r for r in f.ROWS if r["site_code"] == "PUB-FDA-004"]
APP_ROWS = [f.row("PUB-FDA-008", APP)]


def _run(
    deps: Deps, port: FakePort, run_id: str, rows: list[dict[str, str]], *, crash: bool = False
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """targets -> discover -> [render] -> download [-> render -> download] -> finalize."""
    bdeps = browser_handler.BrowserDeps(
        cfg=deps.cfg,
        thresholds=deps.thresholds,
        port=port,
        contact="ops@example.test",
        log=get_logger("test.browser"),
    )
    out = targets_handler.run(
        {"run_id": run_id, "trigger": "manual", "input_csv": put_input(deps, run_id, rows)}, deps
    )
    discovered, results = [], {}
    for src in out["sources"]:
        d = discover.run(src, deps)
        res = []
        for item in d["items"]:
            if item["fetch_route"] == "browser" and not item.get("skip"):
                item = _render(item, bdeps, crash)
            r = download.run(item, deps)
            if r.get("render_again"):
                assert "rendered" not in r
                r = download.run(_render(r, bdeps, crash), deps)
            res.append(r)
        results.update({r["site_code"]: r for r in res})
        discovered.append({"source": d["source"], "status": "OK", "results": res})
    fin = finalize.run({"targets_key": out["targets_key"], "discovered": discovered}, deps)
    return results, fin


def _render(item: dict[str, Any], bdeps: Any, crash: bool) -> dict[str, Any]:
    if crash:  # the state machine's Catch: the error object at $.rendered_error
        return {**item, "rendered_error": {"Error": "Runtime.ExitError", "Cause": "OOM"}}
    rendered = browser_handler.run(item, bdeps)
    json.dumps(rendered)
    return {**item, "rendered": rendered}


@pytest.fixture
def on(deps: Deps) -> Deps:
    deps.browser = True
    return deps


def _summary(deps: Deps, fin: dict[str, Any]) -> dict[str, Any]:
    return json.loads(deps.store.objects.get(fin["summary_key"]))


def test_browser_row_follows_the_main_link_and_records_playwright(on: Deps) -> None:
    on.cfg = _cfg({"wait_for": "a", "main_link": "download pdf"})
    port = FakePort({JS: RenderedPage(JS, 200, page(LINKED).decode())})
    results, fin = _run(on, port, RUN1, ROWS)
    row = results["PUB-FDA-004"]
    assert (row["status"], row["reason"], row["browser_auto"]) == ("NEW", "", True)
    assert row["source_url"] == "https://" + f.HOST + "/files/g.pdf"
    assert port.requests[0].wait_for == "a"
    meta = json.loads(on.store.objects.get(row["meta_key"]))
    check_contract("raw_meta.schema.json", meta)
    assert meta["collector"]["stage"] == "playwright"
    assert meta["page"]["url"] == JS  # the rendered page is kept next to the body
    assert on.clock.sleeps  # type: ignore[attr-defined]  # wait_s before the body request
    summary = _summary(on, fin)
    assert summary["browser"] == {"rows": 1, "auto": 1, "ok": 1, "rendered_again": 0}
    assert summary["automation"]["auto_targets"] == 1
    assert summary["manual_rows"] == []
    on.clock.moment = DAY2  # type: ignore[attr-defined]
    again, _ = _run(on, port, RUN2, ROWS)
    assert again["PUB-FDA-004"]["status"] == "UNCHANGED"  # same render, no fake new version


def test_rendered_page_is_the_body_with_its_version_label(on: Deps) -> None:
    on.cfg = _cfg({"version": "#rev"}, formats=["html"])
    html = LONG_PAGE.replace("<main>", "<main><span id='rev'>Rev. 4</span>")
    port = FakePort({JS: RenderedPage(JS, 200, html)})
    results, _ = _run(on, port, RUN1, ROWS)
    row = results["PUB-FDA-004"]
    assert row["status"] == "NEW"
    assert row["s3_key"].endswith(".html")
    meta = json.loads(on.store.objects.get(row["meta_key"]))
    assert meta["collector"]["stage"] == "playwright"
    assert meta["version_provisional"]["version_label"] == "Rev. 4"
    assert "page" not in meta
    assert on.store.objects.get(row["s3_key"]) == html.encode("utf-8")


def test_rendered_page_without_link_rule_in_a_pdf_source_is_link_rule_missing(on: Deps) -> None:
    on.cfg = _cfg({})
    port = FakePort({JS: RenderedPage(JS, 200, LONG_PAGE)})
    results, fin = _run(on, port, RUN1, ROWS)
    assert (results["PUB-FDA-004"]["status"], results["PUB-FDA-004"]["reason"]) == (
        "BLOCKED",
        "link_rule_missing",
    )
    assert _summary(on, fin)["browser"]["ok"] == 0


@pytest.mark.parametrize(
    ("rendered", "fetch", "status", "reason"),
    [
        (RenderedPage(JS, 200, page(LINKED).decode()), {"main_link": "no"}, "NOT_FOUND", NOLINK),
        (BrowserFailure(WAIT, JS), {"wait_for": "t"}, "ERROR", WAIT),
        (BrowserFailure("domain", "https://x.example.test/"), {}, "QUARANTINED", "domain"),
        (RenderedPage(JS, 403, "<html>no</html>"), {}, "BLOCKED", "http_403"),
        (RenderedPage(JS, 200, page("Access Denied").decode()), {}, "BLOCKED", "block_pattern"),
        (
            RenderedPage(JS, 200, page("<a href='https://x.example.test/a.pdf'>PDF</a>").decode()),
            {"main_link": "pdf"},
            "QUARANTINED",
            "domain",
        ),
        (
            RenderedPage(JS, 200, page("<a href='/private/a.pdf'>PDF</a>").decode()),
            {"main_link": "pdf"},
            "BLOCKED",
            "robots_disallow",
        ),
    ],
)
def test_browser_outcomes(
    on: Deps, rendered: Any, fetch: dict[str, Any], status: str, reason: str
) -> None:
    on.cfg = _cfg(fetch)
    results, _ = _run(on, FakePort({JS: rendered}), RUN1, ROWS)
    row = results["PUB-FDA-004"]
    assert (row["status"], row["reason"]) == (status, reason)
    assert row["s3_key"] is None


def test_browser_lambda_crash_is_error(on: Deps) -> None:
    on.cfg = _cfg({})
    results, _ = _run(on, FakePort(), RUN1, ROWS, crash=True)
    assert (results["PUB-FDA-004"]["status"], results["PUB-FDA-004"]["reason"]) == (
        "ERROR",
        "browser_error",
    )


def test_browser_route_without_a_render_stays_manual(on: Deps) -> None:
    """Targets say browser but the state machine has no browser branch (feature off there)."""
    on.cfg = _cfg({})
    out = targets_handler.run(
        {"run_id": RUN1, "trigger": "manual", "input_csv": put_input(on, RUN1, ROWS)}, on
    )
    item = discover.run(out["sources"][0], on)["items"][0]
    row = download.run(item, on)
    assert (row["status"], row["reason"]) == ("BLOCKED", "manual_required")


def test_feature_off_keeps_the_first_phase_manual_row(deps: Deps) -> None:
    deps.cfg = _cfg({"main_link": "x"})
    results, fin = _run(deps, FakePort(), RUN1, ROWS)
    row = results["PUB-FDA-004"]
    assert (row["status"], row["reason"]) == ("BLOCKED", "manual_required")
    assert "browser_auto" not in row
    assert [m["site_code"] for m in _summary(deps, fin)["manual_rows"]] == ["PUB-FDA-004"]


def test_short_http_html_is_rendered_again(on: Deps) -> None:
    on.cfg = _cfg({})
    on.transport.add(APP, page("<div id='app'>Loading</div>"), content_type="text/html")  # type: ignore[attr-defined]
    port = FakePort({APP: RenderedPage(APP, 200, LONG_PAGE)})
    results, fin = _run(on, port, RUN1, APP_ROWS)
    row = results["PUB-FDA-008"]
    assert (row["status"], row["rendered_again"], row["fetch_route"]) == ("NEW", True, "http")
    meta = json.loads(on.store.objects.get(row["meta_key"]))
    assert meta["collector"]["stage"] == "playwright"
    assert _summary(on, fin)["browser"]["rendered_again"] == 1


def test_short_http_html_without_the_browser_is_recorded_as_is(deps: Deps) -> None:
    deps.cfg = _cfg({})
    short = page("<div id='app'>Loading</div>" + "x" * 80)
    deps.transport.add(APP, short, content_type="text/html")  # type: ignore[attr-defined]
    results, _ = _run(deps, FakePort(), RUN1, APP_ROWS)
    row = results["PUB-FDA-008"]
    assert row["status"] == "NEW"
    assert "rendered_again" not in row

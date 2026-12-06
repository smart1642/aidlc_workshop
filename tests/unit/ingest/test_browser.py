"""Q03 browser render (06-collect-dates.md 14.3, CL-13): pure layer, handler and the Chromium
adapter on a fake Playwright module. No browser runs and no site is called."""

from __future__ import annotations

import binascii
import json
from typing import Any

import pytest

from ingest.collect.browser import render as br
from ingest.collect.browser.chromium import LAUNCH_ARGS, ChromiumBrowser
from ingest.collect.handlers import browser as handler
from rqa_common.config import thresholds
from tests.unit.helpers import REPO_ROOT
from tests.unit.ingest import fake_cfg as f
from tests.unit.ingest.fake_browser import (
    FakePort,
    FakeRequest,
    FakeTimeout,
    Script,
    fake_api,
)

URL = "https://" + f.HOST + "/js"
ALLOWED = (f.HOST, f.FILES)
LIMITS = br.BrowserLimits(
    nav_timeout_s=30, wait_timeout_s=15, idle_timeout_s=5, max_html_bytes=100000,
    max_payload_bytes=50000,
)  # fmt: skip
PAGE = (
    "<html><head><meta charset='euc-kr'></head><body><h1>Guide</h1>"
    "<span id='rev'>  Revision\n 3 </span>"
    "<a href='/files/old.pdf'>Old edition</a>"
    "<a href='/files/g.pdf'>Download the  FINAL guidance</a></body></html>"
)


def _item(**extra: Any) -> dict[str, Any]:
    return {
        "url": URL,
        "kind": "regulation",
        "source": "FDA",
        "site_code": "PUB-FDA-004",
        **extra,
    }


def _render(item: dict[str, Any], port: FakePort, limits: br.BrowserLimits = LIMITS) -> Any:
    ticks = iter([1.0, 1.25])
    return br.render_item(item, ALLOWED, port, limits, "ua/1", clock=lambda: next(ticks))


def test_render_returns_packed_page_link_and_version() -> None:
    port = FakePort({URL: br.RenderedPage(final_url=URL + "#x", status=200, html=PAGE)})
    out = _render(_item(fetch_main_link="download the final", fetch_version="#rev"), port)
    assert out["error"] is None
    assert (out["status"], out["final_url"], out["ms"]) == (200, URL + "#x", 250)
    assert (out["link_rule"], out["link"]) == ("main_link", "https://" + f.HOST + "/files/g.pdf")
    assert out["version_text"] == "Revision 3"
    html = br.unpack_html(out["html_gz"]).decode("utf-8")
    assert "charset='utf-8'" in html  # serialized as UTF-8, so the declaration follows
    assert out["html_bytes"] == len(html.encode("utf-8"))
    req = port.requests[0]
    assert (req.url, req.allowed_domains, req.user_agent, req.wait_for) == (
        URL,
        ALLOWED,
        "ua/1",
        None,
    )
    json.dumps(out)  # the state machine stores it as JSON


def test_link_rules_are_ordered_and_do_not_fall_back() -> None:
    base = "https://" + f.HOST + "/p"
    assert br.pick_link(PAGE, base, main_link=None, link_pattern=r"old\.pdf$", attach_pattern="g")[
        1
    ] == ("https://" + f.HOST + "/files/old.pdf")
    rule, link = br.pick_link(PAGE, base, main_link=None, link_pattern=None, attach_pattern="FINAL")
    assert (rule, link) == ("attach_pattern", "https://" + f.HOST + "/files/g.pdf")
    rule, link = br.pick_link(
        PAGE, base, main_link="nope", link_pattern=r"\.pdf$", attach_pattern=None
    )
    assert (rule, link) == ("main_link", None)  # a wrong main_link is link_not_found, no fallback
    assert br.pick_link(PAGE, base, main_link=None, link_pattern=None, attach_pattern=None) == (
        None,
        None,
    )


def test_list_page_keeps_no_link_and_version_warnings() -> None:
    port = FakePort({URL: br.RenderedPage(final_url=URL, status=200, html=PAGE)})
    out = _render(_item(kind="list_page", link_pattern=r"\.pdf$", fetch_version="div > p"), port)
    assert (out["link"], out["link_rule"]) == (None, None)
    assert out["warnings"] == ["version_selector_unsupported"]
    assert br.read_version(PAGE, ".missing") == (None, ["version_not_found"])
    assert br.read_version(PAGE, None) == (None, [])


def test_host_outside_allowed_domains_is_never_opened() -> None:
    port = FakePort()
    out = _render(_item(url="https://elsewhere.example.test/x"), port)
    assert out["error"] == "domain"
    assert port.requests == []


def test_redirect_outside_allowed_domains_is_domain() -> None:
    port = FakePort({URL: br.RenderedPage("https://elsewhere.example.test/", 200, PAGE)})
    out = _render(_item(), port)
    assert (out["error"], out["final_url"], out["html_gz"]) == (
        "domain",
        "https://elsewhere.example.test/",
        None,
    )


def test_failures_and_size_limits() -> None:
    port = FakePort({URL: br.BrowserFailure(br.BROWSER_WAIT_TIMEOUT, URL + "?late")})
    out = _render(_item(fetch_wait_for="table.docs"), port)
    assert (out["error"], out["final_url"]) == ("browser_wait_timeout", URL + "?late")
    assert port.requests[0].wait_for == "table.docs"
    big = "<html><body>" + "x" * 2000 + "</body></html>"
    small = br.BrowserLimits(30, 15, 5, max_html_bytes=1000, max_payload_bytes=50000)
    port = FakePort({URL: br.RenderedPage(URL, 200, big)})
    out = _render(_item(), port, small)
    assert (out["error"], out["html_bytes"], out["html_gz"]) == (
        "browser_page_too_large",
        len(big),
        None,
    )
    tight = br.BrowserLimits(30, 15, 5, max_html_bytes=100000, max_payload_bytes=10)
    out = _render(_item(), FakePort({URL: br.RenderedPage(URL, 200, big)}), tight)
    assert out["error"] == "browser_page_too_large"


def test_pack_is_stable_and_round_trips() -> None:
    assert br.pack_html("가나다") == br.pack_html("가나다")
    assert br.unpack_html(br.pack_html("가나다")).decode("utf-8") == "가나다"
    with pytest.raises(binascii.Error):
        br.unpack_html("not base64!")


def test_limits_come_from_thresholds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(REPO_ROOT))
    lim = br.BrowserLimits.from_thresholds(thresholds())
    assert lim.max_payload_bytes < 256 * 1024  # Step Functions state limit
    assert lim.nav_timeout_s > 0


# --- handler -----------------------------------------------------------------------------------


def test_handler_renders_with_the_source_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(REPO_ROOT))
    port = FakePort({URL: br.RenderedPage(URL, 200, PAGE)})
    lines: list[dict[str, Any]] = []

    class Log:
        def event(self, name: str, **fields: Any) -> None:
            lines.append({"event": name, **fields})

    deps = handler.BrowserDeps(
        cfg=f.cfg(),
        thresholds=thresholds(),
        port=port,
        contact="ops@example.test",
        log=Log(),  # type: ignore[arg-type]
    )
    out = handler.run({**_item(run_id="collect-2026-12-04", doc_id="FDA-BROWSER")}, deps)
    assert out["error"] is None
    assert port.requests[0].user_agent.endswith("(+ops@example.test)")
    assert port.requests[0].allowed_domains == ALLOWED
    assert lines[0]["stage"] == "playwright"
    assert lines[0]["status"] == "RENDERED"
    port.pages[URL] = br.BrowserFailure(br.BROWSER_ERROR)
    out = handler.run(_item(), deps)
    assert (out["error"], lines[-1]["status"]) == ("browser_error", "RENDER_FAILED")


def test_handler_from_env_uses_chromium(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(REPO_ROOT))
    monkeypatch.delenv("RQA_COLLECTOR_CONTACT", raising=False)
    deps = handler.from_env()
    assert isinstance(deps.port, ChromiumBrowser)
    assert deps.contact is None
    assert deps.user_agent().startswith("rqa-collector/")


# --- Chromium adapter on a fake playwright module -------------------------------------------------


def _req(**changes: Any) -> br.RenderRequest:
    base = {
        "url": URL,
        "allowed_domains": ALLOWED,
        "user_agent": "ua/1",
        "wait_for": None,
        "nav_timeout_s": 30.0,
        "wait_timeout_s": 15.0,
        "idle_timeout_s": 5.0,
    }
    return br.RenderRequest(**{**base, **changes})


def test_chromium_renders_and_guards_requests() -> None:
    script = Script(
        requests=[
            FakeRequest(URL),
            FakeRequest("https://cdn.example.test/a.js", resource_type="script", navigation=False),
            FakeRequest("https://" + f.HOST + "/logo.png", resource_type="image", navigation=False),
            FakeRequest("https://ads.example.test/frame", main_frame=False),
        ],
        final_url=URL + "?r=1",
        html=PAGE,
    )
    api, log = fake_api(script)
    page = ChromiumBrowser(api).render(_req())
    assert (page.final_url, page.status, page.html) == (URL + "?r=1", 200, PAGE)
    assert dict(log["routes"]) == {
        URL: "continue",
        "https://cdn.example.test/a.js": "continue",  # sub-resources may come from a CDN
        "https://" + f.HOST + "/logo.png": "abort:failed",
        "https://ads.example.test/frame": "abort:blockedbyclient",  # a sub-frame: silently
    }
    assert log["launch"]["args"] == list(LAUNCH_ARGS)
    assert log["context"]["accept_downloads"] is False
    assert log["context"]["user_agent"] == "ua/1"
    assert log["goto"] == (URL, "domcontentloaded", 30000.0)
    assert log["idle"] == ("networkidle", 5000.0)
    assert log["closed"] is True


def test_chromium_main_frame_outside_allowed_is_domain() -> None:
    api, log = fake_api(Script(requests=[FakeRequest("https://elsewhere.example.test/")]))
    with pytest.raises(br.BrowserFailure) as e:
        ChromiumBrowser(api).render(_req())
    assert (e.value.reason, e.value.final_url) == ("domain", "https://elsewhere.example.test/")
    assert log["closed"] is True
    late = Script(late_requests=[FakeRequest("https://elsewhere.example.test/next")])
    api, _ = fake_api(late)
    with pytest.raises(br.BrowserFailure, match="domain"):
        ChromiumBrowser(api).render(_req())


def test_chromium_wait_for_timeout_navigation_error_and_idle() -> None:
    api, log = fake_api(Script(wait_error=FakeTimeout("late")))
    with pytest.raises(br.BrowserFailure) as e:
        ChromiumBrowser(api).render(_req(wait_for="table.docs"))
    assert e.value.reason == "browser_wait_timeout"
    assert log["wait_for"] == ("table.docs", "attached", 15000.0)
    assert log["closed"] is True
    api, _ = fake_api(Script(goto_error=FakeTimeout("slow")))
    with pytest.raises(br.BrowserFailure, match="browser_error"):
        ChromiumBrowser(api).render(_req())
    api, _ = fake_api(Script(idle_error=FakeTimeout("busy"), status=None))
    page = ChromiumBrowser(api).render(_req())  # never idle: read as it is
    assert page.status is None


def test_chromium_imports_playwright_lazily() -> None:
    pytest.importorskip("playwright")  # group `browser`; importing launches nothing
    adapter = ChromiumBrowser()
    assert adapter._module().__name__ == "playwright.sync_api"

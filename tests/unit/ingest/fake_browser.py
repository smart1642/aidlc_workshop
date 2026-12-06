"""Fake browser port and a fake `playwright.sync_api` for the Q03 tests (no browser, no network)."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

from ingest.collect.browser.render import BrowserFailure, RenderedPage, RenderRequest


@dataclass
class FakePort:
    """Returns a scripted page per URL (or raises a BrowserFailure); records the requests."""

    pages: dict[str, RenderedPage | BrowserFailure] = field(default_factory=dict)
    requests: list[RenderRequest] = field(default_factory=list)

    def render(self, req: RenderRequest) -> RenderedPage:
        self.requests.append(req)
        got = self.pages.get(req.url)
        if got is None:
            raise AssertionError("unexpected render of " + req.url)
        if isinstance(got, BrowserFailure):
            raise got
        return got


# --- a fake playwright.sync_api ---------------------------------------------------------------


class FakeError(Exception):
    pass


class FakeTimeout(FakeError):
    pass


@dataclass
class FakeRequest:
    url: str
    resource_type: str = "document"
    navigation: bool = True
    main_frame: bool = True

    def is_navigation_request(self) -> bool:
        return self.navigation

    @property
    def frame(self) -> Any:
        return SimpleNamespace(parent_frame=None if self.main_frame else object())


@dataclass
class FakeRoute:
    request: FakeRequest
    outcome: str = ""

    def abort(self, reason: str = "failed") -> None:
        self.outcome = "abort:" + reason

    def continue_(self) -> None:
        self.outcome = "continue"


@dataclass
class Script:
    """What the fake page does: requests seen during goto, then the end state."""

    requests: list[FakeRequest] = field(default_factory=list)
    final_url: str = ""
    status: int | None = 200
    html: str = "<html><body>ok</body></html>"
    goto_error: Exception | None = None
    wait_error: Exception | None = None
    idle_error: Exception | None = None
    late_requests: list[FakeRequest] = field(default_factory=list)


class FakePage:
    def __init__(self, script: Script, log: dict[str, Any]) -> None:
        self.script, self.log = script, log
        self.url = "about:blank"
        self.handler: Any = None

    def route(self, pattern: str, handler: Any) -> None:
        self.handler = handler

    def _run(self, requests: list[FakeRequest]) -> bool:
        aborted_main = False
        for req in requests:
            route = FakeRoute(req)
            self.handler(route)
            self.log.setdefault("routes", []).append((req.url, route.outcome))
            if route.outcome.startswith("abort") and req.navigation and req.main_frame:
                aborted_main = True
        return aborted_main

    def goto(self, url: str, *, wait_until: str, timeout: float) -> Any:
        self.log["goto"] = (url, wait_until, timeout)
        if self._run(self.script.requests):
            raise FakeError("net::ERR_BLOCKED_BY_CLIENT")
        if self.script.goto_error is not None:
            raise self.script.goto_error
        self.url = self.script.final_url or url
        status = self.script.status
        return None if status is None else SimpleNamespace(status=status)

    def wait_for_selector(self, selector: str, *, state: str, timeout: float) -> None:
        self.log["wait_for"] = (selector, state, timeout)
        if self.script.wait_error is not None:
            raise self.script.wait_error

    def wait_for_load_state(self, state: str, *, timeout: float) -> None:
        self.log["idle"] = (state, timeout)
        self._run(self.script.late_requests)
        if self.script.idle_error is not None:
            raise self.script.idle_error

    def content(self) -> str:
        return self.script.html


def fake_api(script: Script) -> tuple[Any, dict[str, Any]]:
    """(module-like object, log of what the adapter asked for)."""
    log: dict[str, Any] = {}

    class Browser:
        def new_context(self, **kwargs: Any) -> Any:
            log["context"] = kwargs
            return SimpleNamespace(new_page=lambda: FakePage(script, log))

        def close(self) -> None:
            log["closed"] = True

    class Chromium:
        def launch(self, **kwargs: Any) -> Browser:
            log["launch"] = kwargs
            return Browser()

    class Manager:
        def __enter__(self) -> Any:
            return SimpleNamespace(chromium=Chromium())

        def __exit__(self, *exc: Any) -> None:
            log["stopped"] = True

    api = SimpleNamespace(sync_playwright=Manager, Error=FakeError, TimeoutError=FakeTimeout)
    return api, log

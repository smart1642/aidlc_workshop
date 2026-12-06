"""Playwright Chromium adapter of the browser port (06-collect-dates.md 14.3, Q03 · CL-13).

Runs in the `rqa-collect-browser` image only (Chromium + Korean fonts, ingest/collect/browser/
Dockerfile); unit tests pass a fake `api` module. Rules kept here:

- a navigation of the main frame to a host outside allowed_domains is aborted -> `domain`
  (sub-frames outside it are aborted silently; images and media are not loaded);
- `fetch.wait_for` must be attached within its timeout -> else `browser_wait_timeout`;
  without it the page is read after network idle, or as it is when it never goes idle;
- no downloads, no service workers, one page per call; the browser closes in every case.
"""

from __future__ import annotations

import contextlib
from types import ModuleType
from typing import Any

from .. import core
from ..core import R
from .render import (
    BROWSER_ERROR,
    BROWSER_WAIT_TIMEOUT,
    BrowserFailure,
    RenderedPage,
    RenderRequest,
)

# Chromium in Lambda: no sandbox (no user namespaces), /dev/shm is small, no GPU, one process.
LAUNCH_ARGS = (
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--no-zygote",
    "--single-process",
)
SKIPPED_RESOURCES = frozenset({"image", "media"})
LOCALE = "ko-KR"


def _ms(seconds: float) -> float:
    return seconds * 1000.0


class ChromiumBrowser:
    """`api` is `playwright.sync_api` (imported on first use when not given)."""

    def __init__(self, api: ModuleType | Any | None = None) -> None:
        self._api = api

    def _module(self) -> Any:
        if self._api is None:
            import playwright.sync_api as api

            self._api = api
        return self._api

    def render(self, req: RenderRequest) -> RenderedPage:
        api = self._module()
        blocked: list[str] = []

        def guard(route: Any) -> None:
            request = route.request
            if request.is_navigation_request() and not core.domain_allowed(
                request.url, req.allowed_domains
            ):
                if request.frame.parent_frame is None:
                    blocked.append(request.url)
                route.abort("blockedbyclient")
                return
            if request.resource_type in SKIPPED_RESOURCES:
                route.abort()
                return
            route.continue_()

        with api.sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=list(LAUNCH_ARGS))
            try:
                context = browser.new_context(
                    user_agent=req.user_agent,
                    accept_downloads=False,
                    service_workers="block",
                    locale=LOCALE,
                )
                page = context.new_page()
                page.route("**/*", guard)
                try:
                    response = page.goto(
                        req.url, wait_until="domcontentloaded", timeout=_ms(req.nav_timeout_s)
                    )
                except api.Error as e:  # TimeoutError is a subclass of Error
                    if blocked:
                        raise BrowserFailure(R.DOMAIN, blocked[0]) from None
                    raise BrowserFailure(BROWSER_ERROR, req.url) from e
                if req.wait_for:
                    try:
                        page.wait_for_selector(
                            req.wait_for, state="attached", timeout=_ms(req.wait_timeout_s)
                        )
                    except api.TimeoutError:
                        raise BrowserFailure(BROWSER_WAIT_TIMEOUT, page.url) from None
                else:
                    # a page that never goes idle is read as it is
                    with contextlib.suppress(api.TimeoutError):
                        page.wait_for_load_state("networkidle", timeout=_ms(req.idle_timeout_s))
                if blocked:  # a script tried to leave allowed_domains after the load
                    raise BrowserFailure(R.DOMAIN, blocked[0])
                return RenderedPage(
                    final_url=str(page.url),
                    status=int(response.status) if response is not None else None,
                    html=str(page.content()),
                )
            finally:
                browser.close()

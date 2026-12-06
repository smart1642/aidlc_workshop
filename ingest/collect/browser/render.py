"""Render one page for the collect state machine (06-collect-dates.md 14.3, Q03 · CL-13).

The browser Lambda only renders: it returns the rendered HTML (gzip + base64, so the state stays
under the Step Functions 256 KiB limit) and the body link it found, and writes nothing (no S3,
no registry). The download Lambda then runs the 1st-phase functions on it: block patterns,
allowed_domains and robots of the body link, file checks, hashes, judgement and records.

The page is untrusted input: text in it is never followed, only the one body link chosen by the
document's own rules (`fetch.main_link` -> `match.link_pattern` -> `match.attach_pattern`).
"""

from __future__ import annotations

import base64
import gzip
import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import urljoin

from rqa_common.config import Thresholds
from rqa_common.dates import select
from rqa_common.errors import ConfigError

from .. import core
from ..core import VERSIONED_KINDS, R

# `reason` values of a failed render (06 7.4, added by Q03)
BROWSER_ERROR = "browser_error"
BROWSER_WAIT_TIMEOUT = "browser_wait_timeout"
BROWSER_PAGE_TOO_LARGE = "browser_page_too_large"
VERSION_MAX_CHARS = 120
_META_CHARSET_RE = re.compile(r"(<meta\b[^>]*?charset\s*=\s*[\"']?)([A-Za-z0-9_-]+)", re.IGNORECASE)
_WS_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class RenderRequest:
    url: str
    allowed_domains: tuple[str, ...]
    user_agent: str
    wait_for: str | None
    nav_timeout_s: float
    wait_timeout_s: float
    idle_timeout_s: float


@dataclass(frozen=True)
class RenderedPage:
    final_url: str
    status: int | None
    html: str


class BrowserFailure(Exception):
    """A render that produced no page: `reason` is one of the values above or `domain`."""

    def __init__(self, reason: str, final_url: str = "") -> None:
        super().__init__(reason)
        self.reason, self.final_url = reason, final_url


class BrowserPort(Protocol):
    def render(self, req: RenderRequest) -> RenderedPage: ...


@dataclass(frozen=True)
class BrowserLimits:
    nav_timeout_s: float
    wait_timeout_s: float
    idle_timeout_s: float
    max_html_bytes: int
    max_payload_bytes: int

    @classmethod
    def from_thresholds(cls, t: Thresholds) -> BrowserLimits:
        return cls(
            nav_timeout_s=float(t.get_int("collect.browser_nav_timeout_s")),
            wait_timeout_s=float(t.get_int("collect.browser_wait_for_timeout_s")),
            idle_timeout_s=float(t.get_int("collect.browser_idle_timeout_s")),
            max_html_bytes=t.get_int("collect.browser_max_html_bytes"),
            max_payload_bytes=t.get_int("collect.browser_max_payload_bytes"),
        )


def pack_html(html: str) -> str:
    """UTF-8 -> gzip (mtime 0, so the same page packs the same) -> base64 text."""
    return base64.b64encode(gzip.compress(html.encode("utf-8"), mtime=0)).decode("ascii")


def unpack_html(packed: str) -> bytes:
    return gzip.decompress(base64.b64decode(packed.encode("ascii"), validate=True))


def utf8_meta(html: str) -> str:
    """The DOM is serialized as UTF-8: a `<meta charset>` naming another encoding would make
    `core.decode_html` read it wrong, so the declared charset becomes utf-8."""
    return _META_CHARSET_RE.sub(lambda m: m.group(1) + "utf-8", html)


def _fold(text: str) -> str:
    return _WS_RE.sub(" ", text).strip().casefold()


def pick_link(
    html: str,
    base_url: str,
    *,
    main_link: str | None,
    link_pattern: str | None,
    attach_pattern: str | None,
) -> tuple[str | None, str | None]:
    """(rule, absolute URL) of the body link; the first rule that is set decides (no fallback to
    the next one, so a wrong rule shows up as link_not_found). `main_link` matches the link text
    as a case- and space-insensitive substring; the patterns are 6.3 5b regexes."""
    if main_link:
        want = _fold(main_link)
        for href, text in core.html_links(html):
            if href and want in _fold(text):
                return "main_link", urljoin(base_url, href)
        return "main_link", None
    for rule, pattern in (("link_pattern", link_pattern), ("attach_pattern", attach_pattern)):
        if pattern:
            return rule, core.find_link(html, base_url, pattern)
    return None, None


def read_version(html: str, selector: str | None) -> tuple[str | None, list[str]]:
    """(text, warnings): the first non-empty text under `fetch.version`, at most 120 chars."""
    if not selector:
        return None, []
    try:
        texts = select(html, selector)
    except ConfigError:
        return None, ["version_selector_unsupported"]
    for text in texts:
        value = _WS_RE.sub(" ", text).strip()
        if value:
            return value[:VERSION_MAX_CHARS], []
    return None, ["version_not_found"]


def render_item(
    item: Mapping[str, Any],
    allowed_domains: Sequence[str],
    port: BrowserPort,
    limits: BrowserLimits,
    user_agent: str,
    *,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """The browser Lambda's output for one document item (stored at `$.rendered`)."""
    started = clock()
    url = str(item["url"])
    out: dict[str, Any] = {
        "url": url,
        "final_url": url,
        "status": None,
        "error": None,
        "html_gz": None,
        "html_bytes": 0,
        "link": None,
        "link_rule": None,
        "version_text": None,
        "warnings": [],
    }

    def done(**changes: Any) -> dict[str, Any]:
        out.update(changes)
        out["ms"] = int((clock() - started) * 1000)
        return out

    allowed = tuple(allowed_domains)
    if not core.domain_allowed(url, allowed):  # never open a host outside allowed_domains
        return done(error=R.DOMAIN)
    req = RenderRequest(
        url=url,
        allowed_domains=allowed,
        user_agent=user_agent,
        wait_for=item.get("fetch_wait_for") or None,
        nav_timeout_s=limits.nav_timeout_s,
        wait_timeout_s=limits.wait_timeout_s,
        idle_timeout_s=limits.idle_timeout_s,
    )
    try:
        page = port.render(req)
    except BrowserFailure as e:
        return done(error=e.reason, final_url=e.final_url or url)
    out.update(final_url=page.final_url, status=page.status)
    if not core.domain_allowed(page.final_url, allowed):
        return done(error=R.DOMAIN)
    html = utf8_meta(page.html)
    size = len(html.encode("utf-8"))
    if size > limits.max_html_bytes:
        return done(error=BROWSER_PAGE_TOO_LARGE, html_bytes=size)
    packed = pack_html(html)
    if len(packed) > limits.max_payload_bytes:
        return done(error=BROWSER_PAGE_TOO_LARGE, html_bytes=size)
    out.update(html_gz=packed, html_bytes=size)
    if item.get("kind") in VERSIONED_KINDS:
        rule, link = pick_link(
            html,
            page.final_url,
            main_link=item.get("fetch_main_link"),
            link_pattern=item.get("link_pattern"),
            attach_pattern=item.get("attach_pattern"),
        )
        out.update(link=link, link_rule=rule)
    version, warnings = read_version(html, item.get("fetch_version"))
    return done(version_text=version, warnings=warnings)

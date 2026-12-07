"""`rqa-collect-browser` (06-collect-dates.md 14.3, Q03): render one document item.

Container Lambda (ingest/collect/browser/Dockerfile, role `rqa-collect-lambda`). It writes
nothing: the output (rendered HTML gzip + base64, body link, version text, or an error reason)
goes to `$.rendered` and the download Lambda records the row with the 1st-phase functions. The
first request already waited `wait_s` in the state machine (Wait state); robots of the page URL
was checked by discover.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from rqa_common.config import Thresholds, settings, thresholds
from rqa_common.logging import RqaLogger, get_logger, mask_url

from .. import VERSION
from ..browser.render import BrowserLimits, BrowserPort, render_item
from ..config import SourcesConfig, load_sources, render_user_agent


@dataclass
class BrowserDeps:
    cfg: SourcesConfig
    thresholds: Thresholds
    port: BrowserPort
    contact: str | None = None
    log: RqaLogger = field(default_factory=lambda: get_logger("collect.browser"))

    def user_agent(self) -> str:
        template = str(self.cfg.defaults.get("user_agent") or "rqa-collector/{version}")
        return render_user_agent(template, VERSION, self.contact)[0]


def run(event: Mapping[str, Any], deps: BrowserDeps) -> dict[str, Any]:
    source = str(event["source"])
    cfg = deps.cfg.doc_cfg(source, deps.cfg.docs_by_site.get(str(event["site_code"])))
    out = render_item(
        event,
        list(cfg["allowed_domains"]),
        deps.port,
        BrowserLimits.from_thresholds(deps.thresholds),
        deps.user_agent(),
    )
    deps.log.event(
        "collect.document",
        run_id=event.get("run_id"),
        source=source,
        doc_id=event.get("doc_id"),
        site_code=event.get("site_code"),
        stage="playwright",
        status="RENDER_FAILED" if out["error"] else "RENDERED",
        reason=out["error"] or "",
        html_bytes=out["html_bytes"],
        ms=out["ms"],
        url=mask_url(str(event.get("url", ""))),
    )
    return out


def from_env() -> BrowserDeps:
    from ..browser.chromium import ChromiumBrowser

    return BrowserDeps(
        cfg=load_sources(),
        thresholds=thresholds(),
        port=ChromiumBrowser(),
        contact=settings().get("collector_contact"),
    )


def handler(event: Mapping[str, Any], context: Any = None) -> dict[str, Any]:
    return run(event, from_env())

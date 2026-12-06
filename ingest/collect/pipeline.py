"""One document from fetch to registry (06-collect-dates.md 6.3 steps 1~11).

`process_item` is the body of the download Lambda; `ingest_body` (steps 6~11 on bytes already in
hand) is shared with manual_put.py, so a file put by hand gets the same checks, hashes, dates,
sidecar and registry shape. Application failures never raise: they become a result `status`
(received decision 수집-R4); only Lambda-level errors reach the state machine's Retry/Catch.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from rqa_common import dates as date_module
from rqa_common.config import Thresholds
from rqa_common.enums import CheckNeeded, CollectorStage, CollectStatus, Kind, SameLabelPolicy
from rqa_common.logging import RqaLogger, get_logger, mask_url

from . import VERSION, conditional, core, guards, harness, renorm, robots
from .config import SourcesConfig
from .core import VERSIONED_KINDS, Prior, R
from .http import DomainError, Fetcher, TransportError
from .lawapi import ApiError, LawApi
from .store import Record, Store

SKIP_STATUS = {
    R.MANUAL_REQUIRED: CollectStatus.BLOCKED.value,
    R.ROBOTS_DISALLOW: CollectStatus.BLOCKED.value,
    R.ROBOTS_UNREACHABLE: CollectStatus.BLOCKED.value,
    "api_not_configured": CollectStatus.BLOCKED.value,
    R.API_NO_MATCH: CollectStatus.NOT_FOUND.value,
    R.API_AMBIGUOUS: CollectStatus.ERROR.value,
}
API_NOT_CONFIGURED = "api_not_configured"


@dataclass
class Context:
    run_id: str
    trigger: str
    store: Store
    cfg: SourcesConfig
    thresholds: Thresholds
    fetcher: Fetcher | None = None
    law: LawApi | None = None
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    sleep: Callable[[float], None] = time.sleep
    log: RqaLogger = field(default_factory=lambda: get_logger("collect.download"))
    robots_cache: dict[str, robots.RobotsRules] = field(default_factory=dict)
    harness: bool = False  # feature harness: the state machine can ask the Harness (Q05, 14.4)


@dataclass
class Body:
    """Bytes of the document body and where they came from."""

    data: bytes
    final_url: str
    content_type: str | None = None
    http: dict[str, Any] | None = None  # sidecar `http` (None for a file put by hand)
    file_name: str | None = None
    page_url: str | None = None  # the page the body link was found on (6.3 5b)
    page_data: bytes | None = None
    direct: bool = False  # body URL chosen by a person (doc row url) or by the link step
    link_url: str | None = None  # the body link found on the page (before redirects)
    file_id: str | None = None  # agency file ID of a hub attachment (ATT#{id}, 14.2)
    stage: str = CollectorStage.DOWNLOAD.value
    api_fields: dict[str, Any] = field(default_factory=dict)


class Early(Exception):
    """An outcome before the file checks (BLOCKED / NOT_FOUND / ERROR / QUARANTINED)."""

    def __init__(
        self,
        status: str,
        reason: str,
        *,
        codes: tuple[str, ...] = (),
        source_url: str = "",
        quarantine: dict[str, Any] | None = None,
        review: list[dict[str, Any]] | None = None,
        linked: Mapping[str, Any] | None = None,
        keep_checked: bool = False,
    ) -> None:
        super().__init__(status + ":" + reason)
        self.status, self.reason, self.codes = status, reason, codes
        self.source_url, self.quarantine = source_url, quarantine
        self.review = review or []  # review.item lines (14.2), written by finalize
        self.linked = linked  # UNCHANGED without a download: the VER item it points to
        self.keep_checked = keep_checked  # Q04 not_due / deferred: DOC.last_checked_at stays


class RenderAgain(Exception):
    """14.2 · 14.3: an http HTML body with too little text; the state machine renders the page
    with the browser Lambda and calls download again (nothing is recorded for this pass)."""


# --- helpers ------------------------------------------------------------------------------------


def robots_key(run_id: str, host: str) -> str:
    from rqa_common import s3keys

    return s3keys.staging_prefix("crawl", run_id) + "robots/" + host + ".txt"


def robots_for(ctx: Context, host: str) -> robots.RobotsRules:
    """Rules of a host: this call's cache -> the run's S3 copy -> fetch once and store (9.2)."""
    if host in ctx.robots_cache:
        return ctx.robots_cache[host]
    key = robots_key(ctx.run_id, host)
    if ctx.store.objects.exists(key):
        rules = robots.parse(ctx.store.objects.get(key).decode("utf-8"))
    else:
        rules = fetch_robots(ctx, host)
        ctx.store.objects.put(key, rules.to_text().encode("utf-8"), content_type="text/plain")
    ctx.robots_cache[host] = rules
    return rules


def _fetcher(ctx: Context) -> Fetcher:
    if ctx.fetcher is None:
        raise RuntimeError("no HTTP fetcher configured for this context")
    return ctx.fetcher


def fetch_robots(ctx: Context, host: str) -> robots.RobotsRules:
    max_bytes = ctx.thresholds.get_int("collect.robots_max_bytes")
    try:
        resp = _fetcher(ctx).get("https://" + host + "/robots.txt", [host], max_bytes=max_bytes)
    except (TransportError, DomainError):
        return robots.RobotsRules(unreachable=True)
    return robots.from_response(resp.status, resp.body, max_bytes=max_bytes)


def _base_codes(kind: str) -> list[str]:
    return [CheckNeeded.LIST_PAGE.value] if kind == Kind.LIST_PAGE.value else []


def _record(ctx: Context, item: Mapping[str, Any], status: str, reason: str = "") -> Record:
    return Record(
        run_id=ctx.run_id,
        source=item["source"],
        doc_id=item["doc_id"],
        site_code=item["site_code"],
        url=item["url"],
        kind=item["kind"],
        status=status,
        reason=reason,
        title=item.get("title") or "",
        trust=item.get("trust") or "",
        doc_status=item.get("doc_status") or "final",
        fetched_at=_iso(ctx.now()),
        ai_assisted=harness.assist_pass(item),  # 14.4: shown apart from `manual`
    )


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def result_of(
    item: Mapping[str, Any], rec: Record, extra: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Download output = manifest item material + site_code (06 6.3)."""
    v = rec.version
    out: dict[str, Any] = {
        "run_id": rec.run_id,
        "source": rec.source,
        "doc_id": rec.doc_id,
        "site_code": rec.site_code,
        "url": rec.url,
        "kind": rec.kind,
        "status": rec.status,
        "reason": rec.reason,
        "check_needed": rec.check_needed,
        "title": item.get("title"),
        "doc_type": item.get("doc_type"),
        "lang": item.get("lang"),
        "issuer": item.get("issuer"),
        "doc_status": rec.doc_status,
        "trust": rec.trust or None,
        "ai_assisted": rec.ai_assisted,
        "file_sha": rec.file_sha,
        "content_hash": rec.content_hash,
        "s3_key": rec.s3_key,
        "meta_key": rec.meta_key,
        "action": "ingest",
        "version_id_provisional": v.version_id if v and rec.versioned else None,
        "version_basis_provisional": v.version_basis if v and rec.versioned else None,
        "change_type": rec.status if rec.status in ("NEW", "CHANGED") else None,
        "stratum": item.get("stratum"),
        "fetch_route": item.get("fetch_route"),
        "source_url": rec.source_url,
    }
    if item.get("robots_override"):
        out["robots_override"] = True  # counted in the run summary (14.2, H-28)
    if item.get("hub"):
        out["hub_auto"] = True  # a hub_match / hub_search row collected automatically (14.2)
    if item.get("fetch_route") == "browser" and not item.get("skip"):
        out["browser_auto"] = True  # a browser row collected by rqa-collect-browser (14.3)
    if "rendered" in item and item.get("fetch_route") != "browser":
        out["rendered_again"] = True  # a short http body rendered by the browser (14.2 · 14.3)
    out.update(extra or {})
    return out


def early_result(
    ctx: Context, item: Mapping[str, Any], e: Early, prior: Prior | None = None
) -> dict[str, Any]:
    rec = _record(ctx, item, e.status, e.reason)
    rec.check_codes = [*e.codes, *_base_codes(item["kind"])]
    rec.source_url = e.source_url
    rec.keep_checked = e.keep_checked
    if e.linked is not None:
        rec.same_version = e.linked
    if e.quarantine is not None:
        ctx.store.put_quarantine(
            ctx.run_id,
            rec.source,
            rec.doc_id,
            e.quarantine.get("file_sha"),
            e.quarantine.get("ext", ".bin"),
            e.quarantine.get("data"),
            {k: v for k, v in e.quarantine.items() if k != "data"},
        )
    rec = ctx.store.record(rec, prior or ctx.store.prior(rec.source, rec.doc_id))
    return result_of(item, rec, {"review": e.review} if e.review else None)


# --- fetching (6.3 steps 3~5c) ------------------------------------------------------------------


def _get(
    ctx: Context,
    url: str,
    allowed: list[str],
    wait_s: float,
    headers: Mapping[str, str] | None = None,
) -> Any:
    try:
        resp = _fetcher(ctx).get_with_retry(url, allowed, wait_s=wait_s, extra_headers=headers)
    except DomainError as e:
        raise Early(
            CollectStatus.QUARANTINED.value,
            R.DOMAIN,
            source_url=e.url,
            quarantine={"reason": R.DOMAIN, "url": e.url, "checks": {}},
        ) from None
    except TransportError as e:
        status = (
            CollectStatus.BLOCKED.value
            if e.kind == "connect_timeout"
            else (CollectStatus.ERROR.value)
        )
        from .http import FAIL_REASON

        raise Early(status, FAIL_REASON.get(e.kind, R.CONNECT_TIMEOUT)) from None
    if headers and resp.status == 304:  # Q04: the caller turns it into UNCHANGED(not_modified)
        return resp
    outcome = core.http_outcome(resp.status)
    if outcome.status is not None:
        raise Early(outcome.status, outcome.reason or "", source_url=resp.url)
    return resp


def _blocked(ctx: Context, cfg: Mapping[str, Any], url: str, body: bytes) -> None:
    hit = core.block_match(
        url,
        body,
        cfg.get("block_patterns") or [],
        ctx.thresholds.get_int("collect.block_scan_bytes"),
    )
    if hit is not None:
        raise Early(
            CollectStatus.BLOCKED.value,
            R.BLOCK_PATTERN,
            codes=(CheckNeeded.CRAWL_SUSPECT.value,),
            source_url=url,
        )


def robots_ok(ctx: Context, item: Mapping[str, Any], url: str) -> bool:
    """robots.txt allows the URL, or the document row has a reviewed exception (14.2, H-28)."""
    return bool(item.get("robots_override")) or robots_for(ctx, core.host_of(url)).allowed(url)


def fetch_http(
    ctx: Context,
    item: Mapping[str, Any],
    cfg: Mapping[str, Any],
    *,
    on_link: Callable[[str], None] | None = None,
) -> Body:
    """6.3 steps 3~5b. `on_link` sees the body link before it is requested (may raise Early)."""
    allowed = list(cfg["allowed_domains"])
    wait_s = float(item.get("wait_s") or 0)
    pattern = item.get("link_pattern")
    linked_step = item["kind"] in VERSIONED_KINDS and bool(pattern)
    cond = conditional.validators(ctx.store, item, ctx.trigger)  # Q04 (14.1)
    headers = None if linked_step or cond is None else cond.for_url(item["url"])
    resp = _get(ctx, item["url"], allowed, wait_s, headers)
    _not_modified(resp, headers, cond)
    _blocked(ctx, cfg, resp.url, resp.body)
    page_url = page_data = link_url = None
    direct = bool(item.get("direct_url"))
    if linked_step:
        html = core.decode_html(resp.body, resp.header("content-type"))
        link = core.find_link(html, resp.url, pattern)
        if link is None:
            raise Early(CollectStatus.NOT_FOUND.value, R.LINK_NOT_FOUND, source_url=resp.url)
        if not core.domain_allowed(link, allowed):
            raise Early(
                CollectStatus.QUARANTINED.value,
                R.DOMAIN,
                source_url=link,
                quarantine={"reason": R.DOMAIN, "url": link, "checks": {}},
            )
        if not robots_ok(ctx, item, link):
            raise Early(CollectStatus.BLOCKED.value, R.ROBOTS_DISALLOW, source_url=link)
        if on_link is not None:
            on_link(link)
        ctx.sleep(wait_s)
        page_url, page_data, link_url = resp.url, resp.body, link
        headers = cond.for_url(link) if cond is not None else None
        resp = _get(ctx, link, allowed, wait_s, headers)
        _not_modified(resp, headers, cond)
        _blocked(ctx, cfg, resp.url, resp.body)
        direct = True
    return Body(
        data=resp.body,
        final_url=resp.url,
        content_type=resp.header("content-type"),
        http={
            "status": resp.status,
            "content_type": resp.header("content-type"),
            "etag": resp.header("etag"),
            "last_modified": resp.header("last-modified"),
            "length": len(resp.body),
        },
        file_name=core.file_name_of(resp.header("content-disposition"), resp.url),
        page_url=page_url,
        page_data=page_data,
        direct=direct,
        link_url=link_url,
    )


def _not_modified(
    resp: Any, headers: Mapping[str, str] | None, cond: conditional.Conditional | None
) -> None:
    """304 to a conditional request (Q04, 14.1): UNCHANGED(not_modified) linked to the version
    of the stored validators (regulation) or to nothing (a page without versions)."""
    if headers and cond is not None and resp.status == 304:
        raise Early(
            CollectStatus.UNCHANGED.value,
            R.NOT_MODIFIED,
            codes=tuple(str(c) for c in (cond.linked or {}).get("check_codes") or ()),
            source_url=resp.url,
            linked=cond.linked,
        )


# --- hub matching (14.2) -------------------------------------------------------------------------


def hub_key(run_id: str, url: str) -> str:
    """staging/crawl/run_id=…/hub/{sha16}.html: a hub page read once per run (never raw/)."""
    from rqa_common import s3keys

    return (
        s3keys.staging_prefix("crawl", run_id)
        + "hub/"
        + core.sha256_hex(url.encode())[:16]
        + ".html"
    )


def _hub_page(ctx: Context, item: Mapping[str, Any], cfg: Mapping[str, Any]) -> tuple[str, bool]:
    """(html, fetched now). Hub pages shared by many rows are requested once per run."""
    key = hub_key(ctx.run_id, item["url"])
    if ctx.store.objects.exists(key):
        return ctx.store.objects.get(key).decode("utf-8"), False
    resp = _get(ctx, item["url"], list(cfg["allowed_domains"]), float(item.get("wait_s") or 0))
    _blocked(ctx, cfg, resp.url, resp.body)
    html = core.decode_html(resp.body, resp.header("content-type"))
    ctx.store.objects.put(key, html.encode("utf-8"), content_type="text/html; charset=utf-8")
    return html, True


def fetch_hub(ctx: Context, item: Mapping[str, Any], cfg: Mapping[str, Any]) -> Body:
    """hub_match: hub page -> the one link naming the document -> 6.3 5b·5c as an http item.
    hub_search: search result page -> the one post -> its attachment (`match.attach_pattern`).

    0 or 2+ candidate links: BLOCKED(hub_mapping_missing) + a review line, no URL is built.
    An attachment already received (ATT#{file_id}) is not downloaded again."""
    hub = dict(item.get("hub") or {})
    html, fetched = _hub_page(ctx, item, cfg)
    title = str(item.get("title") or "")
    code = guards.doc_code(title, hub.get("code_pattern"))
    found = guards.hub_candidates(html, item["url"], code=code, title=title)
    if len(found) != 1:
        raise Early(
            CollectStatus.BLOCKED.value,
            R.HUB_MAPPING_MISSING,
            source_url=item["url"],
            review=[
                guards.review_line(
                    kind=guards.HUB_MAPPING_MISSING,
                    run_id=ctx.run_id,
                    doc_id=item["doc_id"],
                    reason=R.HUB_MAPPING_MISSING,
                    source_url=item["url"],
                    evidence=("code " + code) if code else ("title " + title),
                    payload={"site_code": item["site_code"], "candidates": found[:5]},
                )
            ],
        )
    link = found[0]
    if not core.domain_allowed(link, list(cfg["allowed_domains"])):
        raise Early(
            CollectStatus.QUARANTINED.value,
            R.DOMAIN,
            source_url=link,
            quarantine={"reason": R.DOMAIN, "url": link, "checks": {}},
        )
    if not robots_ok(ctx, item, link):
        raise Early(CollectStatus.BLOCKED.value, R.ROBOTS_DISALLOW, source_url=link)
    if fetched:
        ctx.sleep(float(item.get("wait_s") or 0))
    search = item.get("fetch_route") == "hub_search"
    pattern = item.get("attach_pattern") if search else item.get("link_pattern")
    sub = {**item, "url": link, "direct_url": False, "link_pattern": pattern}
    if search and not pattern:
        raise Early(CollectStatus.BLOCKED.value, R.LINK_RULE_MISSING, source_url=link)

    def known(att_url: str) -> None:
        fid = guards.file_id(att_url, hub.get("file_id_pattern"))
        if not fid:
            return
        pk = core_pk(item)
        att = ctx.store.registry.get(pk, guards.att_sk(fid))
        ver = ctx.store.registry.get(pk, str(att["ver_sk"])) if att and att.get("ver_sk") else None
        if ver is not None:
            raise Early(
                CollectStatus.UNCHANGED.value, R.KNOWN_ATTACHMENT, source_url=att_url, linked=ver
            )

    body = fetch_http(ctx, sub, cfg, on_link=known)
    body.file_id = guards.file_id(body.link_url or body.final_url, hub.get("file_id_pattern"))
    return body


def core_pk(item: Mapping[str, Any]) -> str:
    from .store import doc_pk

    return doc_pk(str(item["source"]), str(item["doc_id"]))


def fetch_api(ctx: Context, item: Mapping[str, Any]) -> Body:
    if ctx.law is None:
        raise Early(CollectStatus.BLOCKED.value, API_NOT_CONFIGURED)
    try:
        api_id = item.get("api_id")
        fields = dict(item.get("api_fields") or {})
        if not api_id:
            api_id, fields = ctx.law.resolve(
                item["api_kind"], item.get("title") or "", item["url"], item.get("api_params")
            )
        data = ctx.law.body(item["api_kind"], str(api_id))
    except ApiError as e:
        raise Early(e.status, e.reason) from None
    except TransportError as e:
        from .http import FAIL_REASON

        raise Early(CollectStatus.ERROR.value, FAIL_REASON.get(e.kind, R.CONNECT_TIMEOUT)) from None
    return Body(
        data=data,
        final_url=item["url"],
        content_type="application/xml",
        http={
            "status": 200,
            "content_type": "application/xml",
            "etag": None,
            "last_modified": None,
            "length": len(data),
        },
        file_name=None,
        direct=True,
        stage=CollectorStage.API.value,
        api_fields=fields,
    )


# --- browser (14.3, Q03) -------------------------------------------------------------------------


def fetch_browser(ctx: Context, item: Mapping[str, Any], cfg: Mapping[str, Any]) -> Body:
    """The page rendered by `rqa-collect-browser` (`item["rendered"]`) -> 6.3 steps 5~5c.

    The rendered page goes through the same block patterns; its body link (picked in the browser
    Lambda by fetch.main_link / match.*) through allowed_domains, robots and `wait_s`, and is
    then downloaded over HTTP. Without a body link the rendered page is the body. A browser
    Lambda that crashed (`rendered_error`, the state machine's Catch) is ERROR(browser_error);
    a browser row without a render (feature playwright off) stays BLOCKED(manual_required)."""
    from .browser.render import unpack_html

    rendered = item.get("rendered")
    if item.get("rendered_error") is not None:
        raise Early(CollectStatus.ERROR.value, R.BROWSER_ERROR, source_url=str(item["url"]))
    if not isinstance(rendered, Mapping):
        raise Early(CollectStatus.BLOCKED.value, R.MANUAL_REQUIRED)
    allowed = list(cfg["allowed_domains"])
    final = str(rendered.get("final_url") or item["url"])
    error = rendered.get("error")
    if error == R.DOMAIN:
        raise Early(
            CollectStatus.QUARANTINED.value,
            R.DOMAIN,
            source_url=final,
            quarantine={"reason": R.DOMAIN, "url": final, "checks": {}},
        )
    if error:
        raise Early(CollectStatus.ERROR.value, str(error), source_url=final)
    status = rendered.get("status")
    if status is None or not rendered.get("html_gz"):
        raise Early(CollectStatus.ERROR.value, R.BROWSER_ERROR, source_url=final)
    outcome = core.http_outcome(int(status))
    if outcome.status is not None:
        raise Early(outcome.status, outcome.reason or "", source_url=final)
    html = unpack_html(str(rendered["html_gz"]))
    _blocked(ctx, cfg, final, html)
    version = rendered.get("version_text")
    fields = {"version_label": str(version)} if version else {}  # fetch.version -> label only
    ctype = "text/html; charset=utf-8"  # the DOM is serialized as UTF-8
    link = rendered.get("link")
    if item["kind"] in VERSIONED_KINDS and rendered.get("link_rule") and not link:
        raise Early(CollectStatus.NOT_FOUND.value, R.LINK_NOT_FOUND, source_url=final)
    if item["kind"] in VERSIONED_KINDS and link:
        link = str(link)
        if not core.domain_allowed(link, allowed):
            raise Early(
                CollectStatus.QUARANTINED.value,
                R.DOMAIN,
                source_url=link,
                quarantine={"reason": R.DOMAIN, "url": link, "checks": {}},
            )
        if not robots_ok(ctx, item, link):
            raise Early(CollectStatus.BLOCKED.value, R.ROBOTS_DISALLOW, source_url=link)
        wait_s = float(item.get("wait_s") or 0)
        ctx.sleep(wait_s)
        resp = _get(ctx, link, allowed, wait_s)
        _blocked(ctx, cfg, resp.url, resp.body)
        return Body(
            data=resp.body,
            final_url=resp.url,
            content_type=resp.header("content-type"),
            http={
                "status": resp.status,
                "content_type": resp.header("content-type"),
                "etag": resp.header("etag"),
                "last_modified": resp.header("last-modified"),
                "length": len(resp.body),
            },
            file_name=core.file_name_of(resp.header("content-disposition"), resp.url),
            page_url=final,
            page_data=html,
            direct=True,
            link_url=link,
            stage=CollectorStage.PLAYWRIGHT.value,
            api_fields=fields,
        )
    return Body(
        data=html,
        final_url=final,
        content_type=ctype,
        http={
            "status": int(status),
            "content_type": ctype,
            "etag": None,
            "last_modified": None,
            "length": len(html),
        },
        file_name=None,
        direct=bool(item.get("direct_url")),
        stage=CollectorStage.PLAYWRIGHT.value,
        api_fields=fields,
    )


# --- Harness AI assist (14.4, Q05) ---------------------------------------------------------------

ASSIST_REFUSED = frozenset({"http_401", "http_403", "http_451"})  # login / access refused


def fetch_harness(ctx: Context, item: Mapping[str, Any], cfg: Mapping[str, Any]) -> Body:
    """The body at the address the Harness proposed (`item["harness"]`, 14.4 steps 3~5).

    The Harness only proposes; this function checks the address like a body link (allowed_domains
    -> robots -> `wait_s`) and downloads it over HTTP with the same block patterns. Failures:
    no answer / bad JSON / `not_found` / download error -> ERROR(ai_assist_failed); `blocked`,
    a block pattern or http 401/403/451 -> BLOCKED(ai_assist_blocked, crawl_suspect); an address
    outside allowed_domains -> QUARANTINED(domain) as in 5b; robots -> BLOCKED(robots_disallow)."""
    url0 = str(item["url"])
    if item.get("harness_error") is not None:
        raise Early(CollectStatus.ERROR.value, harness.AI_ASSIST_FAILED, source_url=url0)
    t = ctx.thresholds
    try:
        answer = harness.parse_answer(
            item.get("harness"),
            max_chars=t.get_int("collect.harness_answer_max_chars"),
            url_max_chars=t.get_int("collect.harness_url_max_chars"),
        )
    except harness.AnswerError:
        raise Early(CollectStatus.ERROR.value, harness.AI_ASSIST_FAILED, source_url=url0) from None
    if answer.status == harness.BLOCKED:
        raise Early(
            CollectStatus.BLOCKED.value,
            harness.AI_ASSIST_BLOCKED,
            codes=(CheckNeeded.CRAWL_SUSPECT.value,),
            source_url=url0,
        )
    if answer.status != harness.FOUND or answer.url is None:
        raise Early(CollectStatus.ERROR.value, harness.AI_ASSIST_FAILED, source_url=url0)
    url = answer.url
    allowed = list(cfg["allowed_domains"])
    if not core.domain_allowed(url, allowed):
        raise Early(
            CollectStatus.QUARANTINED.value,
            R.DOMAIN,
            source_url=url,
            quarantine={"reason": R.DOMAIN, "url": url, "checks": {}},
        )
    if not robots_ok(ctx, item, url):
        raise Early(CollectStatus.BLOCKED.value, R.ROBOTS_DISALLOW, source_url=url)
    wait_s = float(item.get("wait_s") or 0)
    ctx.sleep(wait_s)
    try:
        resp = _get(ctx, url, allowed, wait_s)
        _blocked(ctx, cfg, resp.url, resp.body)
    except Early as e:
        if e.status == CollectStatus.QUARANTINED.value:
            raise  # a redirect outside allowed_domains stays a domain quarantine
        if e.reason == R.BLOCK_PATTERN or e.reason in ASSIST_REFUSED:
            raise Early(
                CollectStatus.BLOCKED.value,
                harness.AI_ASSIST_BLOCKED,
                codes=(CheckNeeded.CRAWL_SUSPECT.value,),
                source_url=e.source_url or url,
            ) from None
        raise Early(
            CollectStatus.ERROR.value, harness.AI_ASSIST_FAILED, source_url=e.source_url or url
        ) from None
    return Body(
        data=resp.body,
        final_url=resp.url,
        content_type=resp.header("content-type"),
        http={
            "status": resp.status,
            "content_type": resp.header("content-type"),
            "etag": resp.header("etag"),
            "last_modified": resp.header("last-modified"),
            "length": len(resp.body),
        },
        file_name=core.file_name_of(resp.header("content-disposition"), resp.url),
        direct=True,  # an address checked here, like a body link (5c does not apply)
        link_url=url,
        stage=CollectorStage.HARNESS.value,
    )


def assist_extra(ctx: Context, item: Mapping[str, Any]) -> dict[str, Any]:
    """`ai_assist` of an assisted result: the rule failure it repaired and the proposal (run
    summary and logs only; the date candidate is never a date column)."""
    assist = dict(item.get("assist") or {})
    candidate = None
    if item.get("harness_error") is None:
        try:
            candidate = harness.parse_answer(
                item.get("harness"),
                max_chars=ctx.thresholds.get_int("collect.harness_answer_max_chars"),
                url_max_chars=ctx.thresholds.get_int("collect.harness_url_max_chars"),
            ).candidate()
        except harness.AnswerError:
            candidate = None
    return {
        "ai_assist": {
            "rule_status": assist.get("status"),
            "rule_reason": assist.get("reason"),
            "candidate": candidate,
            "harness_error": item.get("harness_error") is not None,
        }
    }


def assist_request(
    ctx: Context, item: Mapping[str, Any], cfg: Mapping[str, Any], e: Early
) -> dict[str, Any]:
    """The item back to the state machine with `assist` (nothing recorded, no host state): the
    state machine asks the Harness with `assist.prompt` and calls download again (14.4)."""
    formats = list(item.get("formats") or cfg.get("formats") or [])
    ctx.log.event(
        "collect.document",
        run_id=ctx.run_id,
        source=item["source"],
        doc_id=item["doc_id"],
        site_code=item["site_code"],
        stage="download",
        status="AI_ASSIST",
        reason=e.reason,
        url=mask_url(str(item.get("url", ""))),
    )
    return {
        **item,
        "assist": {
            "status": e.status,
            "reason": e.reason,
            "prompt": harness.request_text(item, cfg, formats, e.reason),
        },
    }


def _wants_render_again(ctx: Context, item: Mapping[str, Any], body: Body, text: str) -> bool:
    return (
        bool(item.get("browser_retry"))
        and body.stage == CollectorStage.DOWNLOAD.value
        and core.sniff_format(body.data) == "html"
        and len(text) < ctx.thresholds.get_int("collect.browser_retry_min_chars")
    )


# --- steps 6~11 on bytes in hand (shared with manual_put) ----------------------------------------


def ingest_body(ctx: Context, item: Mapping[str, Any], body: Body) -> dict[str, Any]:
    src = ctx.cfg.source(item["source"])
    cfg = ctx.cfg.doc_cfg(item["source"], ctx.cfg.docs_by_site.get(item["site_code"]))
    kind = item["kind"]
    versioned = kind in VERSIONED_KINDS
    formats = list(item.get("formats") or cfg.get("formats") or [])
    if not versioned and "html" not in formats:
        formats.append("html")  # list_page / not_a_regulation: the page itself (5c not applied)
    detected = core.sniff_format(body.data)
    if (
        versioned
        and detected == "html"
        and core.accepted_format(detected, formats) is None
        and not body.direct
        and body.stage != CollectorStage.MANUAL.value
    ):
        raise Early(CollectStatus.BLOCKED.value, R.LINK_RULE_MISSING, source_url=body.final_url)
    t = ctx.thresholds
    check = core.check_file(
        body.data,
        formats=formats,
        content_type=body.content_type,
        size=cfg.get("size") or {},
        unzip_max_bytes=int(cfg.get("unzip", {}).get("max_bytes", 209715200)),
        scan_min_chars=int(cfg.get("scan", {}).get("min_chars_per_page", 50)),
        html_sniff_bytes=t.get_int("collect.html_sniff_bytes"),
    )
    file_sha = core.sha256_hex(body.data)
    if not check.ok:
        raise Early(
            CollectStatus.QUARANTINED.value,
            check.reason or R.UNREADABLE,
            source_url=body.final_url,
            quarantine={
                "reason": check.reason,
                "url": body.final_url,
                "checks": check.checks(),
                "file_sha": file_sha,
                "ext": check.ext,
                "data": body.data,
            },
        )
    if _wants_render_again(ctx, item, body, check.text or ""):
        raise RenderAgain()
    prior = ctx.store.prior(item["source"], item["doc_id"])
    measured = check.text is not None and not check.needs_ocr  # a scan has no body length
    text_chars = len(check.text or "") if measured else None
    if (
        kind == Kind.REGULATION.value
        and text_chars is not None
        and guards.shrunk(
            prior.latest, text_chars, check.fmt, guards.ShrinkLimits.from_thresholds(t)
        )
    ):  # 14.2: a block or maintenance page that slipped past block_patterns
        raise Early(
            CollectStatus.BLOCKED.value,
            R.SHRINK,
            codes=(CheckNeeded.CRAWL_SUSPECT.value,),
            source_url=body.final_url,
        )
    hash_cfg = cfg.get("hash") or {}
    same_file = _prior_hash_for_file(kind, file_sha, prior)
    if same_file is not None:  # 6.3 step 8: same bytes as before, no text extraction needed
        chash, basis = same_file
    else:
        chash, basis = core.content_hash(
            body.data,
            check.text,
            mode=hash_cfg.get("mode", "text"),
            strip_patterns=hash_cfg.get("strip_patterns") or [],
            min_chars=t.get_int("collect.hash_min_text_chars"),
            scanned=check.needs_ocr,
        )
    judgement = core.judge(kind, file_sha, chash, prior)
    judgement = renorm.rejudge(  # Q04 (7.1 · 14.1): hash_norm_version changed since a version
        ctx.store,
        t,
        kind,
        file_sha,
        chash,
        prior,
        judgement,
        renorm.HashRules(
            mode=hash_cfg.get("mode", "text"),
            strip_patterns=hash_cfg.get("strip_patterns") or [],
            min_chars=t.get_int("collect.hash_min_text_chars"),
            formats=formats,
            unzip_max_bytes=int(cfg.get("unzip", {}).get("max_bytes", 209715200)),
            scan_min_chars=int(cfg.get("scan", {}).get("min_chars_per_page", 50)),
            html_sniff_bytes=t.get_int("collect.html_sniff_bytes"),
        ),
    )
    fetched = ctx.now()
    rec = _record(ctx, item, judgement.status)
    rec.file_sha, rec.content_hash, rec.hash_basis = file_sha, chash, basis
    rec.hash_norm_version = core.HASH_NORM_VERSION
    rec.source_url = body.final_url
    rec.etag = (body.http or {}).get("etag")
    rec.last_modified = (body.http or {}).get("last_modified")
    rec.same_version = judgement.same_version
    rec.check_codes = _base_codes(kind)
    rec.text_chars, rec.fmt, rec.size_bytes = text_chars, check.fmt, len(body.data)
    rec.file_id = body.file_id
    latest = prior.latest or {}
    if (
        kind == Kind.REGULATION.value
        and judgement.status == CollectStatus.UNCHANGED.value
        and latest.get("ver_sk")
        and (judgement.same_version or {}).get("version_id")
        and (judgement.same_version or {}).get("SK") != latest.get("ver_sk")
    ):  # 14.2: back to a past version (gone from a list for a day): LATEST goes back to it
        rec.reason = R.REVERTED
    review: list[dict[str, Any]] = []
    if versioned:
        limits = date_module.DateLimits.from_thresholds(t)  # dates.* (10.1 · 10.2)
        head, tail = date_module.split_text(check.text or "", limits)
        found = date_module.identify_dates(
            cfg,
            item,
            api_fields=body.api_fields or None,
            page_html=_page_html(body, detected),
            text_head=head,
            text_tail=tail,
            file_name=body.file_name,
            fetched_at=fetched,
            suspect_block=False,  # a blocked page never gets here (Early with crawl_suspect)
            limits=limits,
        )
        rec.dates = {
            **found.date_fields(),
            "date_basis": found.date_basis,
            "date_snippet": core.snippet(found.date_snippet),
            "confidence": found.confidence,
            "dates_sig": date_module.dates_sig(cfg.get("date_rules")),
        }
        rec.check_codes += list(found.check_needed)
        if rec.versioned:
            rec.version = core.provisional_version(rec.dates, fetched, prior.versions)
            if rec.version.same_date:
                rec.check_codes.append(CheckNeeded.SAME_DATE_REVIEW.value)
    extra: dict[str, Any] = {
        "prev_content_hash": judgement.prev_content_hash,
        "needs_ocr": check.needs_ocr,
        "mime": check.mime,
    }
    drop = float((cfg.get("size") or {}).get("drop_ratio", 0.5))
    if rec.versioned and guards.size_dropped(latest.get("bytes"), len(body.data), drop):
        extra["warnings"] = ["size_drop"]  # warning only (14.2); the shrink rule decides
    if (
        rec.versioned
        and kind == Kind.REGULATION.value
        and rec.version is not None
        and rec.version.same_date
        and guards.same_label_policy(cfg) == SameLabelPolicy.REVIEW.value
    ):
        review = hold_same_label(ctx, item, src, body, check, rec, prior)
    if rec.versioned:
        page = None
        if body.page_data is not None and body.page_url:
            page_sha = core.sha256_hex(body.page_data)
            page_key = ctx.store.put_raw(
                rec.source, rec.doc_id, page_sha, ".html", body.page_data, "text/html"
            )
            page = {"url": body.page_url, "file_sha": page_sha, "s3_key": page_key}
        rec.s3_key = ctx.store.put_raw(
            rec.source, rec.doc_id, file_sha, check.ext, body.data, check.mime
        )
        meta = sidecar(ctx, item, src, body, check, rec, page)
        rec.meta_key = ctx.store.put_meta(rec.source, rec.doc_id, file_sha, meta)
    rec = ctx.store.record(rec, prior)
    if review:
        extra["review"] = review
    return result_of(item, rec, extra)


def _page_html(body: Body, detected: str | None) -> str | None:
    """HTML for `date_rules` `where: page`: the page the body link was found on, or the rendered
    page itself when it is the body (14.3: date rules run on the rendered screen)."""
    if body.page_data:
        return core.decode_html(body.page_data)
    if body.stage == CollectorStage.PLAYWRIGHT.value and detected == "html":
        return core.decode_html(body.data, body.content_type)
    return None


def hold_same_label(
    ctx: Context,
    item: Mapping[str, Any],
    src: Mapping[str, Any],
    body: Body,
    check: core.FileCheck,
    rec: Record,
    prior: Prior,
) -> list[dict[str, Any]]:
    """`same_label_policy: review` (14.2, D-072 · D-073): no new version. The body and its
    sidecar go to review/same_label/run_id=…/ and DOC gets `pending_review`; the row becomes
    UNCHANGED(same_label_held) linked to the LATEST version. The same body again later is not
    stored again (no new review line either). Returns the review lines to write."""
    from rqa_common import s3keys

    latest = prior.latest or {}
    by_sk = {str(v.get("SK")): v for v in prior.versions}
    rec.status, rec.reason = CollectStatus.UNCHANGED.value, R.SAME_LABEL_HELD
    rec.same_version = by_sk.get(str(latest.get("ver_sk"))) or {"SK": latest.get("ver_sk")}
    rec.text_chars = None  # LATEST keeps the length of the version it points to
    pending = dict((prior.doc or {}).get("pending_review") or {})
    if pending.get("file_sha") == rec.file_sha:
        return []
    key = s3keys.review_same_label_key(
        ctx.run_id, rec.source, rec.doc_id, str(rec.file_sha), check.ext
    )
    ctx.store.objects.put(key, body.data, content_type=check.mime)
    meta = sidecar(ctx, item, src, body, check, rec, None)
    meta_key = s3keys.review_same_label_meta_key(
        ctx.run_id, rec.source, rec.doc_id, str(rec.file_sha)
    )
    ctx.store.put_checked_json("raw_meta.schema.json", meta_key, meta)
    rec.doc_extra["pending_review"] = {
        "file_sha": rec.file_sha,
        "content_hash": rec.content_hash,
        "s3_key": key,
        "run_id": ctx.run_id,
    }
    v = rec.version
    return [
        guards.review_line(
            kind=guards.SAME_LABEL_CHANGED,
            run_id=ctx.run_id,
            doc_id=rec.doc_id,
            reason=R.SAME_LABEL_HELD,
            file_sha=rec.file_sha,
            version_id=str(latest.get("version_id") or "") or None,
            source_url=body.final_url,
            evidence=rec.dates.get("date_snippet") or None,
            payload={
                "site_code": rec.site_code,
                "s3_key": key,
                "meta_key": meta_key,
                "content_hash": rec.content_hash,
                "version_id_if_approved": v.version_id if v else None,
            },
        )
    ]


def _prior_hash_for_file(kind: str, file_sha: str, prior: Prior) -> tuple[str, str] | None:
    if kind == Kind.REGULATION.value and prior.latest and prior.latest.get("file_sha") == file_sha:
        return str(prior.latest["content_hash"]), str(prior.latest.get("hash_basis") or "text")
    for v in prior.versions if kind in VERSIONED_KINDS else ():
        if v.get("file_sha") == file_sha:
            return str(v["content_hash"]), str(v.get("hash_basis") or "text")
    doc = prior.doc or {}
    if (
        kind not in VERSIONED_KINDS
        and doc.get("last_file_sha") == file_sha
        and doc.get("content_hash")
    ):
        return str(doc["content_hash"]), str(doc.get("hash_basis") or "text")
    return None


def sidecar(
    ctx: Context,
    item: Mapping[str, Any],
    src: Mapping[str, Any],
    body: Body,
    check: core.FileCheck,
    rec: Record,
    page: dict[str, Any] | None,
) -> dict[str, Any]:
    """raw/{source}/{doc_id}/{file_sha}.meta.json (8.2, contracts/raw_meta.schema.json)."""
    v = rec.version
    if v is None:
        raise ValueError("a sidecar needs the provisional version")
    meta: dict[str, Any] = {
        "schema_version": "1.0",
        "url": item["url"],
        "final_url": body.final_url,
        "file_name": body.file_name,
        "http": body.http,
        "fetched_at": rec.fetched_at,
        "run_id": ctx.run_id,
        "trigger": ctx.trigger,
        "collector": {"stage": body.stage, "version": VERSION, "image": None},
        "ai_assisted": rec.ai_assisted,
        "checks": check.checks(),
        "hash": {
            "content_hash": rec.content_hash,
            "hash_basis": rec.hash_basis,
            "hash_norm_version": rec.hash_norm_version,
        },
        "version_provisional": {
            "version_id": v.version_id,
            "version_basis": v.version_basis,
            "version_label": rec.dates.get("version_label"),
        },
        "dates": {
            "effective_date": rec.dates.get("effective_date"),
            "date_basis": rec.dates.get("date_basis") or "collection",
            "date_snippet": rec.dates.get("date_snippet") or "",
            "confidence": rec.dates.get("confidence"),
        },
        "license": src.get("license", ""),
        "attribution": src.get("attribution", ""),
    }
    if page is not None:
        meta["page"] = page
    return meta


# --- not fetched this run (Q04, 14.1) -------------------------------------------------------------


def not_fetched(ctx: Context, item: Mapping[str, Any], reason: str) -> Early:
    """`not_due` / `deferred`: UNCHANGED copying the previous result row of the same site_code
    (its version link -> dates, check codes, source URL). Without one, a regulation points to
    LATEST. DOC.last_checked_at is not moved, so the document stays due for the next run."""
    from .store import doc_pk, res_sk

    pk = doc_pk(str(item["source"]), str(item["doc_id"]))
    doc = ctx.store.registry.get(pk, "DOC") or {}
    prev = None
    if doc.get("last_run_id"):
        prev = ctx.store.registry.get(pk, res_sk(str(doc["last_run_id"]), str(item["site_code"])))
    prev = prev or {}
    linked_sk = str(prev.get("linked_sk") or "")
    if not linked_sk and item["kind"] == Kind.REGULATION.value:
        linked_sk = str((ctx.store.registry.get(pk, "LATEST") or {}).get("ver_sk") or "")
    linked = ctx.store.registry.get(pk, linked_sk) if linked_sk else None
    codes = [str(c) for c in prev.get("check_codes") or () if c != CheckNeeded.LIST_PAGE.value]
    return Early(
        CollectStatus.UNCHANGED.value,
        reason,
        codes=tuple(codes),
        source_url=str(prev.get("source_url") or ""),
        linked=linked,
        keep_checked=True,
    )


# --- the download Lambda body ---------------------------------------------------------------------


def _browser_pass(item: Mapping[str, Any]) -> bool:
    """A browser row, or the second pass of a short http body (the state carries the render)."""
    return (
        item.get("fetch_route") == "browser"
        or "rendered" in item
        or item.get("rendered_error") is not None
    )


def process_item(ctx: Context, item: Mapping[str, Any]) -> dict[str, Any]:
    """6.3 for one document item. Never raises for an application failure."""
    started = time.monotonic()
    try:
        skip = item.get("skip")
        host = None if skip or item.get("api_kind") else core.host_of(str(item["url"]))
        state = ctx.store.registry.get(guards.host_pk(host), "STATE") if host else None
        limit = ctx.thresholds.get_int("collect.host_fail_streak")
        if skip in (R.NOT_DUE, R.DEFERRED):
            result = early_result(ctx, item, not_fetched(ctx, item, str(skip)))
        elif skip:
            result = early_result(ctx, item, Early(SKIP_STATUS.get(skip, "BLOCKED"), skip))
        elif host and guards.host_blocked(state, ctx.run_id, limit):
            result = early_result(ctx, item, Early(CollectStatus.BLOCKED.value, R.HOST_SKIPPED))
        else:
            cfg: Mapping[str, Any] = {}
            try:
                cfg = ctx.cfg.doc_cfg(item["source"], ctx.cfg.docs_by_site.get(item["site_code"]))
                if harness.assist_pass(item):
                    body = fetch_harness(ctx, item, cfg)
                elif item.get("api_kind"):
                    body = fetch_api(ctx, item)
                elif _browser_pass(item):
                    body = fetch_browser(ctx, item, cfg)
                elif item.get("hub"):
                    body = fetch_hub(ctx, item, cfg)
                else:
                    body = fetch_http(ctx, item, cfg)
                result = ingest_body(ctx, item, body)
            except Early as e:
                if ctx.harness and cfg and harness.wants_assist(item, e.status, e.reason):
                    return assist_request(ctx, item, cfg, e)  # 14.4: rule path failed
                result = early_result(ctx, item, e)
            except RenderAgain:
                ctx.log.event(
                    "collect.document",
                    run_id=ctx.run_id,
                    source=item["source"],
                    doc_id=item["doc_id"],
                    site_code=item["site_code"],
                    stage="download",
                    status="RENDER_AGAIN",
                    reason="",
                    url=mask_url(str(item.get("url", ""))),
                )
                return {**item, "render_again": True}  # no record, no host state (14.3)
        if harness.assist_pass(item):
            result.update(assist_extra(ctx, item))
        if host:  # 14.2: failures in a row of one host in one run (HOST#{host}/STATE)
            new = guards.next_state(state, ctx.run_id, host, result["reason"], _iso(ctx.now()))
            if new is not None:
                ctx.store.registry.transact([{"Put": {"Item": new}}])
    finally:
        ms = int((time.monotonic() - started) * 1000)
    ctx.log.event(
        "collect.document",
        run_id=ctx.run_id,
        source=item["source"],
        doc_id=item["doc_id"],
        site_code=item["site_code"],
        stage="download",
        status=result["status"],
        reason=result["reason"],
        file_sha=result.get("file_sha"),
        ms=ms,
        url=mask_url(str(item.get("url", ""))),
    )
    return result

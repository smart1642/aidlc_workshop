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
from rqa_common.enums import CheckNeeded, CollectorStage, CollectStatus, Kind
from rqa_common.logging import RqaLogger, get_logger, mask_url

from . import VERSION, core, robots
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
    ) -> None:
        super().__init__(status + ":" + reason)
        self.status, self.reason, self.codes = status, reason, codes
        self.source_url, self.quarantine = source_url, quarantine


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
    out.update(extra or {})
    return out


def early_result(
    ctx: Context, item: Mapping[str, Any], e: Early, prior: Prior | None = None
) -> dict[str, Any]:
    rec = _record(ctx, item, e.status, e.reason)
    rec.check_codes = [*e.codes, *_base_codes(item["kind"])]
    rec.source_url = e.source_url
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
    return result_of(item, rec)


# --- fetching (6.3 steps 3~5c) ------------------------------------------------------------------


def _get(ctx: Context, url: str, allowed: list[str], wait_s: float) -> Any:
    try:
        resp = _fetcher(ctx).get_with_retry(url, allowed, wait_s=wait_s)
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


def fetch_http(ctx: Context, item: Mapping[str, Any], cfg: Mapping[str, Any]) -> Body:
    allowed = list(cfg["allowed_domains"])
    wait_s = float(item.get("wait_s") or 0)
    resp = _get(ctx, item["url"], allowed, wait_s)
    _blocked(ctx, cfg, resp.url, resp.body)
    page_url = page_data = None
    direct = bool(item.get("direct_url"))
    pattern = item.get("link_pattern")
    if item["kind"] in VERSIONED_KINDS and pattern:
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
        if not robots_for(ctx, core.host_of(link)).allowed(link):
            raise Early(CollectStatus.BLOCKED.value, R.ROBOTS_DISALLOW, source_url=link)
        ctx.sleep(wait_s)
        page_url, page_data = resp.url, resp.body
        resp = _get(ctx, link, allowed, wait_s)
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
    )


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
    prior = ctx.store.prior(item["source"], item["doc_id"])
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
    fetched = ctx.now()
    rec = _record(ctx, item, judgement.status)
    rec.file_sha, rec.content_hash, rec.hash_basis = file_sha, chash, basis
    rec.hash_norm_version = core.HASH_NORM_VERSION
    rec.source_url = body.final_url
    rec.etag = (body.http or {}).get("etag")
    rec.last_modified = (body.http or {}).get("last_modified")
    rec.same_version = judgement.same_version
    rec.check_codes = _base_codes(kind)
    if versioned:
        limits = date_module.DateLimits.from_thresholds(t)  # dates.* (10.1 · 10.2)
        head, tail = date_module.split_text(check.text or "", limits)
        found = date_module.identify_dates(
            cfg,
            item,
            api_fields=body.api_fields or None,
            page_html=core.decode_html(body.page_data) if body.page_data else None,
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
    return result_of(item, rec, extra)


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


# --- the download Lambda body ---------------------------------------------------------------------


def process_item(ctx: Context, item: Mapping[str, Any]) -> dict[str, Any]:
    """6.3 for one document item. Never raises for an application failure."""
    started = time.monotonic()
    try:
        skip = item.get("skip")
        if skip:
            result = early_result(ctx, item, Early(SKIP_STATUS.get(skip, "BLOCKED"), skip))
        else:
            try:
                cfg = ctx.cfg.doc_cfg(item["source"], ctx.cfg.docs_by_site.get(item["site_code"]))
                body = fetch_api(ctx, item) if item.get("api_kind") else fetch_http(ctx, item, cfg)
                result = ingest_body(ctx, item, body)
            except Early as e:
                result = early_result(ctx, item, e)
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

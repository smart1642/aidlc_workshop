"""`rqa-parse-lambda` (07-parse-ingest-kb.md 3): one manifest item = one call.

Event (built by Map A of the ingest state machine, P05):

    {"item": {<manifest item>}, "ingest_run_id": "ingest-2026-12-10",
     "group": [<manifest items of the same doc_id, fetched_at ascending>]}

OCR (Q06, 07 14, D-124): Map A adds `"ocr": true`. A PDF with scan pages and no
`_ocr/textract.json` gets `_ocr/scan.pdf` (the scan pages only) and the answer
`{"status": "needs_ocr", "ocr": {input_key, output_prefix, scan_pages}, "event": {...}}`; the state
machine runs Textract on it and calls again with `ocr_job_id` (the output pages are joined into
`textract.json` once per file) or with `ocr_failed` (the scan pages are left out as in phase 1).
A later parse of the same file reads `textract.json` and does not ask again.

Steps 0-8 of 07 3. Reads raw/ + .meta.json (+ the page HTML), the bundled sources.yaml /
clause_rules.yaml / thresholds, the registry VER# items (read only) and the clauses.json heads
of the group items processed before this one. Writes parsed/... (immutable: an existing object is
kept) and staging/review/run_id={ingest_run_id}/{doc_id}.{file_sha}.jsonl. Returns the summary.
No Aurora, no registry writes, no external calls.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import PurePosixPath
from typing import Any

from ingest.collect import core as collect_core
from ingest.collect.config import SourcesConfig, load_sources
from rqa_common import ports
from rqa_common.config import Thresholds, thresholds
from rqa_common.errors import ConfigError, NotFoundError
from rqa_common.s3keys import ocr_key, parsed_prefix, staging_prefix

from .adapters import detect_format, scan_pages
from .adapters.api_xml import parse_api_xml
from .adapters.kordoc import sdk_engine
from .adapters.textract import merge_output, read_doc, scan_pdf
from .blocks import AdapterError
from .cli import dumps, outputs
from .pipeline import KordocEngine, ParseInput, final_dates, parse_document, review_lines
from .rules import Rules, load_rules
from .version import parser_version

LOG = logging.getLogger(__name__)
SUMMARY_KEYS = (
    "doc_id", "source", "file_sha", "registry_sk", "version_id", "version_basis",
    "version_label", "published_at", "effective_at", "repealed_date", "doc_status",
    "parsed_prefix", "parser_version", "clause_count", "status", "review_kinds", "method",
)  # fmt: skip  # method: Q07, `baseline` results are loaded with their review (07 15)


@dataclass
class Deps:
    store: ports.ObjectStore
    registry: ports.Registry
    cfg: SourcesConfig
    thresholds: Thresholds | Mapping[str, Any]
    rules: Rules
    kordoc_engine: KordocEngine | None = field(default=None)
    kordoc_version: str | None = None


def from_env() -> Deps:
    rt = ports.runtime()
    if rt.registry is None or rt.object_store is None:
        raise ConfigError("the runtime profile needs registry and object_store adapters")
    return Deps(
        store=rt.object_store,
        registry=rt.registry,
        cfg=load_sources(),
        thresholds=thresholds(),
        rules=load_rules(),
        kordoc_engine=sdk_engine,
    )


def doc_pk(source: str, doc_id: str) -> str:
    return "DOC#" + source + "#" + doc_id


def ver_sk(version_id: str, content_hash: str) -> str:
    return "VER#" + version_id + "#" + content_hash


def _ext(key: str | None) -> str:
    return PurePosixPath(key or "").suffix.lower().lstrip(".")


def _json(store: ports.ObjectStore, key: str | None) -> dict[str, Any] | None:
    if not key or not store.exists(key):
        return None
    data: dict[str, Any] = json.loads(store.get(key).decode("utf-8"))
    return data


def find_version(
    registry: ports.Registry, pk: str, item: Mapping[str, Any]
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """(this version's VER# item or None, all VER# items of the document) - step 0."""
    versions = registry.query(pk, "VER#")
    vid, chash = item.get("version_id_provisional"), item.get("content_hash")
    if vid and chash:
        hit = registry.get(pk, ver_sk(str(vid), str(chash)))
        if hit is not None:
            return hit, versions
    for v in versions:
        if v.get("file_sha") == item["file_sha"]:
            return v, versions
    return None, versions


@dataclass
class Group:
    """What the other items of the same doc_id tell about version numbers (step 6)."""

    taken: list[dict[str, Any]]  # {"version_id": ...} the `.rN` numbering compares against
    format_changed: tuple[str, str] | None = None


def group_versions(
    deps: Deps,
    item: Mapping[str, Any],
    group: Sequence[Mapping[str, Any]],
    versions: Sequence[Mapping[str, Any]],
    pv: str,
) -> Group:
    """Registry VER# items of other content hashes (minus this batch's items) + the final
    version_id of the batch items processed before this one (their clauses.json heads)."""
    source, doc_id = item["source"], item["doc_id"]
    chash = item.get("content_hash")
    batch_sks = {
        ver_sk(str(g["version_id_provisional"]), str(g["content_hash"]))
        for g in group
        if g.get("version_id_provisional") and g.get("content_hash")
    }
    batch_hashes = {g.get("content_hash") for g in group}
    taken = [
        {"version_id": v["version_id"]}
        for v in versions
        if v.get("content_hash") != chash
        and v.get("SK") not in batch_sks
        and v.get("content_hash") not in batch_hashes
        and v.get("version_id")
    ]
    for g in group:
        if g.get("file_sha") == item["file_sha"]:
            break
        head = _json(
            deps.store,
            parsed_prefix(source, doc_id, str(g["file_sha"]), pv) + "clauses.json",
        )
        if head is not None:
            taken.append({"version_id": head["version_id"]})
            continue
        report = _json(
            deps.store, parsed_prefix(source, doc_id, str(g["file_sha"]), pv) + "report.json"
        )
        if report is not None:
            taken.append({"version_id": report["version_id"]})
    previous = [
        v
        for v in versions
        if v.get("ingested_at") and v.get("content_hash") != chash and v.get("s3_key")
    ]
    changed = None
    if previous:
        latest = max(previous, key=lambda v: (int(v.get("version_ord") or 0), str(v["SK"])))
        old, new = _ext(latest.get("s3_key")), _ext(item.get("s3_key"))
        if old and new and old != new:
            changed = (old, new)
    return Group(taken, changed)


def _fetched_at(meta: Mapping[str, Any] | None, item: Mapping[str, Any]) -> datetime:
    raw = (meta or {}).get("fetched_at") or item.get("fetched_at")
    if not raw:
        raise NotFoundError("no fetched_at for " + str(item["doc_id"]))
    moment = datetime.fromisoformat(str(raw))
    if moment.tzinfo is None:
        raise ConfigError("fetched_at needs a time zone: " + repr(raw))
    return moment


def _inputs(
    deps: Deps, item: Mapping[str, Any], doc_row: Mapping[str, Any] | None
) -> tuple[bytes, dict[str, Any] | None, dict[str, Any]]:
    data = deps.store.get(str(item["s3_key"]))
    meta = _json(deps.store, item.get("meta_key"))
    cfg = deps.cfg.doc_cfg(item["source"], doc_row)
    return data, meta, cfg


def _page_html(deps: Deps, meta: Mapping[str, Any] | None) -> str | None:
    page = (meta or {}).get("page")
    if not page or not page.get("s3_key"):
        return None
    return collect_core.decode_html(deps.store.get(str(page["s3_key"])))


def _summary(**values: Any) -> dict[str, Any]:
    return {k: values.get(k) for k in SUMMARY_KEYS}


def rebuild(
    deps: Deps,
    item: Mapping[str, Any],
    doc_row: Mapping[str, Any] | None,
    prefix: str,
    pv: str,
    registry_sk: str | None,
) -> dict[str, Any]:
    """Step 1: the report exists, so only the summary is made again."""
    report = _json(deps.store, prefix + "report.json") or {}
    clauses = _json(deps.store, prefix + "clauses.json")
    first = ((clauses or {}).get("clauses") or [{}])[0]
    data, meta, cfg = _inputs(deps, item, doc_row)
    fmt = detect_format(data)
    api_fields = None
    if fmt == "xml":
        try:
            api_fields = parse_api_xml(data).api_fields
        except AdapterError:
            api_fields = None
    dates = final_dates(
        ParseInput(
            data=data,
            source=item["source"],
            doc_id=item["doc_id"],
            source_cfg=cfg,
            doc_row=doc_row,
            fetched_at=_fetched_at(meta, item),
            file_name=(meta or {}).get("file_name"),
            content_type=((meta or {}).get("http") or {}).get("content_type"),
            page_html=_page_html(deps, meta),
        ),
        fmt,
        api_fields,
        deps.thresholds,
    )
    failed = clauses is None
    verdict = report.get("verdict", "review")
    return _summary(
        doc_id=item["doc_id"],
        source=item["source"],
        file_sha=item["file_sha"],
        registry_sk=registry_sk,
        version_id=(clauses or report).get("version_id"),
        version_basis=first.get("version_basis"),
        version_label=((meta or {}).get("version_provisional") or {}).get("version_label"),
        published_at=first.get("published_at"),
        effective_at=first.get("effective_at"),
        repealed_date=dates.repealed_date,
        doc_status=item.get("doc_status") or "final",
        parsed_prefix=prefix,
        parser_version=pv,
        clause_count=int(report.get("clause_count") or 0),
        status="failed" if failed else verdict,
        review_kinds=list(report.get("review_kinds") or []),
        method=(clauses or report).get("method"),
    )


def _put_new(store: ports.ObjectStore, key: str, data: bytes, content_type: str) -> None:
    if not store.exists(key):
        store.put(key, data, content_type=content_type)


@dataclass
class OcrStep:
    doc: dict[str, Any] | None = None  # textract.json to parse with
    ask: dict[str, Any] | None = None  # needs_ocr answer for the state machine


def _is_pdf(data: bytes) -> bool:
    try:
        return detect_format(data) == "pdf"
    except AdapterError:
        return False


def job_parts(store: ports.ObjectStore, prefix: str) -> list[dict[str, Any]]:
    """Textract OutputConfig files `{prefix}1`, `{prefix}2`, ... in number order."""
    names = [k for k in store.list(prefix) if k[len(prefix) :].isdigit()]
    names.sort(key=lambda k: int(k[len(prefix) :]))
    return [json.loads(store.get(k).decode("utf-8")) for k in names]


def ocr_step(
    deps: Deps,
    event: Mapping[str, Any],
    item: Mapping[str, Any],
    data: bytes,
    cfg: Mapping[str, Any],
) -> OcrStep:
    """What the version needs from Textract (07 14). Not a PDF, no scan page or OCR off: nothing."""
    if not _is_pdf(data):
        return OcrStep()
    source, doc_id, file_sha = str(item["source"]), str(item["doc_id"]), str(item["file_sha"])
    key = ocr_key(source, doc_id, file_sha)
    base = key.rsplit("/", 1)[0] + "/"
    if deps.store.exists(key):
        return OcrStep(doc=read_doc(deps.store.get(key)))
    scan_min = int((cfg.get("scan") or {}).get("min_chars_per_page", 50))
    scan = scan_pages(data, scan_min)
    job = event.get("ocr_job_id")
    if job and scan:
        try:
            parts = job_parts(deps.store, base + "out/" + str(job) + "/")
            if not parts:
                raise AdapterError("textract", "no output files for job " + str(job))
            doc = merge_output(parts, scan, str(job))
        except (AdapterError, ValueError) as e:
            LOG.warning("textract output of %s/%s not used: %s", source, doc_id, e)
            return OcrStep()
        _put_new(deps.store, key, dumps(doc), "application/json")
        return OcrStep(doc=doc)
    if event.get("ocr_failed"):
        LOG.warning("textract failed for %s/%s; scan pages left out", source, doc_id)
        return OcrStep()
    if not event.get("ocr") or not scan:
        return OcrStep()
    pdf_key = base + "scan.pdf"
    _put_new(deps.store, pdf_key, scan_pdf(data, scan), "application/pdf")
    return OcrStep(
        ask={
            "status": "needs_ocr",
            "doc_id": doc_id,
            "source": source,
            "file_sha": file_sha,
            "ocr": {"input_key": pdf_key, "output_prefix": base + "out", "scan_pages": scan},
            "event": {k: event[k] for k in ("item", "group", "ingest_run_id") if k in event},
        }
    )


def run(event: Mapping[str, Any], deps: Deps) -> dict[str, Any]:
    item = event["item"]
    run_id = str(event["ingest_run_id"])
    group = list(event.get("group") or [item])
    source, doc_id, file_sha = str(item["source"]), str(item["doc_id"]), str(item["file_sha"])
    doc_row = deps.cfg.doc(doc_id)
    if doc_row is not None and doc_row["source"] != source:
        raise ConfigError(doc_id + " belongs to source " + str(doc_row["source"]))
    pv = parser_version(deps.rules, doc_row, kordoc=deps.kordoc_version)
    prefix = parsed_prefix(source, doc_id, file_sha, pv)
    pk = doc_pk(source, doc_id)
    found, versions = find_version(deps.registry, pk, item)
    registry_sk = str(found["SK"]) if found else None

    # step 0; `force_reprocess` skips only this check (Q09, D-049): parsed/ is not rewritten
    skip = found and found.get("ingested_at") and found.get("parsed_prefix") == prefix
    if skip and not item.get("force_reprocess"):
        return _summary(
            doc_id=doc_id,
            source=source,
            file_sha=file_sha,
            registry_sk=registry_sk,
            version_id=found.get("version_id"),
            version_basis=found.get("version_basis"),
            version_label=found.get("version_label") or None,
            published_at=found.get("published_at") or None,
            effective_at=found.get("effective_date") or None,
            repealed_date=found.get("repealed_date") or None,
            doc_status=item.get("doc_status") or found.get("doc_status") or "final",
            parsed_prefix=prefix,
            parser_version=pv,
            clause_count=0,
            status="skipped",
            review_kinds=[],
        )
    if deps.store.exists(prefix + "report.json"):  # step 1
        return rebuild(deps, item, doc_row, prefix, pv, registry_sk)

    data, meta, cfg = _inputs(deps, item, doc_row)
    ocr = ocr_step(deps, event, item, data, cfg)
    if ocr.ask is not None:
        return ocr.ask
    grp = group_versions(deps, item, group, versions, pv)
    extra = []
    if grp.format_changed:
        extra.append(("format_changed", grp.format_changed[0] + "->" + grp.format_changed[1]))
    out = parse_document(
        ParseInput(
            data=data,
            source=source,
            doc_id=doc_id,
            source_cfg=cfg,
            doc_row=doc_row,
            fetched_at=_fetched_at(meta, item),
            file_name=(meta or {}).get("file_name"),
            content_type=((meta or {}).get("http") or {}).get("content_type"),
            page_html=_page_html(deps, meta),
            prior_versions=grp.taken,
            extra_problems=extra,
            content_hash=item.get("content_hash"),
            ocr_doc=ocr.doc,
        ),
        rules=deps.rules,
        thresholds=deps.thresholds,
        kordoc_engine=deps.kordoc_engine,
        kordoc_version=deps.kordoc_version,
    )
    if out.parser_version != pv:  # pragma: no cover - same inputs, same version
        raise ConfigError("parser_version changed during the call")
    files = outputs(out)
    # report.json last: its presence means "done" for step 1 of a rerun
    for name in sorted(files, key=lambda n: n == "report.json"):
        _put_new(deps.store, prefix + name, dumps(files[name]), "application/json")
    lines = review_lines(
        out, run_id=run_id, doc_id=doc_id, file_sha=file_sha, source_url=item.get("url")
    )
    if lines:
        body = "".join(json.dumps(ln, ensure_ascii=False) + "\n" for ln in lines)
        key = staging_prefix("review", run_id) + doc_id + "." + file_sha + ".jsonl"
        deps.store.put(key, body.encode("utf-8"), content_type="application/x-ndjson")
    return _summary(
        doc_id=doc_id,
        source=source,
        file_sha=file_sha,
        registry_sk=registry_sk,
        version_id=out.version_id,
        version_basis=out.version_basis,
        version_label=out.dates.version_label
        or ((meta or {}).get("version_provisional") or {}).get("version_label"),
        published_at=out.published_at,
        effective_at=out.effective_at,
        repealed_date=out.repealed_date,
        doc_status=item.get("doc_status") or "final",
        parsed_prefix=prefix,
        parser_version=pv,
        clause_count=int(out.report["clause_count"]),
        status=out.status,
        review_kinds=out.review_kinds,
        method=out.method,
    )


def handler(event: Mapping[str, Any], context: Any = None) -> dict[str, Any]:
    return run(event, from_env())

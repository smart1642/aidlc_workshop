"""One version file -> blocks.json + clauses.json + report.json (07-parse-ingest-kb.md 3).

No AWS here: the handler reads S3 / the registry and hands bytes and rows in; the CLI reads local
files. Steps 2-7 of 07 3:

2. adapter -> blocks, schema check 1 (a failure fails the version); scan pages of a PDF take the
   Textract blocks of `_ocr/textract.json` when the handler hands it in (Q06)
3. running headers / footers, the small text rules and line-end hyphens (`textfix`, Q06), the
   method (`pick_method`: `outline` for outline-numbered documents), number labels; translation
   blocks and the 신구조문 대비표 are left out of the split (coverage.known, report)
4-5. split + clause_key (rqa_common.ids)
6. final dates: `identify_dates` with the inputs collect used (api_fields, page_html, text head /
   tail, file_name, fetched_at, the `dates.*` limits; the text comes from the same extractors as
   collect, ingest.collect.core, and is cut by `rqa_common.dates.split_text`) -> version_id via
   `provisional_version` against the other versions of the document (`.rN` for a date already
   taken by another content hash)
4b. general-rule fallback (Q07, 07 15, D-040 / D-126): when the clauses drop (0, or below
   `expected_clauses * parse.clause_drop_ratio`) the version is split again with the general
   number chain (`numbered`, kept when it gives at least 2 valid clauses) or else `whole`; the
   result is `method: baseline` and keeps the `rules_mismatch` review (reason `baseline`); a
   version with no text to split stays a clause drop
7. quality -> report.json, schema check 2 (+ `ocr_low_conf` for scan pages whose mean Textract
   line confidence is below `parse.ocr_conf_min`; `rules_reviewed` = document row `reviewed_hash`
   equals the content hash, when the row has one)

A failed version (invalid / duplicate key, schema failure, adapter failure) gets blocks.json (when
the adapter produced valid blocks) and report.json but no clauses.json.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from typing import Any

from ingest.collect import core as collect_core
from rqa_common import ids
from rqa_common.dates import DateLimits, DateResult, identify_dates, split_text
from rqa_common.enums import ReviewKind, VersionBasis
from rqa_common.schemas import schema_version_of

from .adapters import detect_format, run_adapter
from .adapters.textract import page_confidence
from .blocks import AdapterError, AdapterOutput
from .headers import assign_labels, mark_headers
from .quality import evaluate
from .rules import Rules
from .split import SplitContext, SplitResult, choose_method, pick_method, split
from .textfix import cleanup_blocks, compared_table, dehyphenate, foreign_blocks
from .version import parser_version

LOG = logging.getLogger(__name__)
BLOCKS_SCHEMA_VERSION = schema_version_of("blocks.schema.json")
CLAUSES_SCHEMA_VERSION = schema_version_of("clauses.schema.json")
DOMESTIC = frozenset({"LAW", "MFDS"})
BASELINE = "baseline"
BASELINE_MIN_NUMBERED = 2  # the numbered chain is kept when it gives at least this many clauses
KordocEngine = Callable[[bytes], Mapping[str, Any]]


@dataclass
class ParseInput:
    data: bytes
    source: str
    doc_id: str
    source_cfg: Mapping[str, Any]  # defaults <- source row <- document row (sources.yaml)
    doc_row: Mapping[str, Any] | None
    fetched_at: datetime
    file_name: str | None = None
    content_type: str | None = None
    page_html: str | None = None
    prior_versions: Sequence[Mapping[str, Any]] = ()  # VER items of other content hashes
    extra_problems: Sequence[tuple[str, str]] = ()  # e.g. format_changed from the handler
    content_hash: str | None = None  # manifest item (rules_reviewed, Q06)
    ocr_doc: Mapping[str, Any] | None = None  # _ocr/textract.json of the file (Q06)

    @property
    def file_sha(self) -> str:
        return ids.file_sha(self.data)


@dataclass
class ParseOutput:
    parser_version: str
    method: str
    version_id: str
    version_basis: str
    version_label: str | None
    dates: DateResult
    blocks_doc: dict[str, Any] | None
    clauses_doc: dict[str, Any] | None
    report: dict[str, Any]
    status: str  # ok | review | failed
    problems: list[tuple[str, str]] = field(default_factory=list)

    @property
    def review_kinds(self) -> list[str]:
        return list(self.report.get("review_kinds") or [])

    @property
    def published_at(self) -> str | None:
        return self.dates.published_at

    @property
    def effective_at(self) -> str | None:
        return self.dates.effective_date

    @property
    def repealed_date(self) -> str | None:
        return self.dates.repealed_date


@lru_cache(maxsize=4)
def _validator(name: str) -> Any:
    import jsonschema

    from rqa_common.config import bundle_path

    schema = json.loads(bundle_path("contracts/" + name).read_text(encoding="utf-8"))
    return jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())


def schema_errors(name: str, doc: Mapping[str, Any]) -> list[str]:
    errors = sorted(_validator(name).iter_errors(doc), key=lambda e: list(e.absolute_path))
    return ["/".join(str(p) for p in e.absolute_path) + ": " + e.message for e in errors]


# --- step 6: dates ------------------------------------------------------------------------------


def date_text(
    data: bytes, fmt: str | None, cfg: Mapping[str, Any], content_type: str | None
) -> str:
    """The text collect hashed and read dates from (ingest.collect.core.check_file)."""
    try:
        if fmt == "pdf":
            return collect_core.pdf_info(data).text
        if fmt == "hwpx":
            limit = int((cfg.get("unzip") or {}).get("max_bytes", 209715200))
            return collect_core.hwpx_text(data, max_bytes=limit)
        if fmt == "xml":
            return collect_core.xml_text(data)
        if fmt == "html":
            return collect_core.html_text(collect_core.decode_html(data, content_type))
    except Exception:  # collect would have quarantined it; dates then fall back to collection
        return ""
    return ""  # hwp: no text in phase 1 (content hash = file_sha)


def final_dates(
    inp: ParseInput,
    fmt: str | None,
    api_fields: Mapping[str, Any] | None,
    thresholds: Mapping[str, Any],
) -> DateResult:
    """Dates from the same inputs and `dates.*` limits as collect (ingest/collect/pipeline.py)."""
    limits = DateLimits.from_thresholds(thresholds)
    text = date_text(inp.data, fmt, inp.source_cfg, inp.content_type)
    text_head, text_tail = split_text(text, limits)
    row = {"source": inp.source, "doc_id": inp.doc_id, **(inp.doc_row or {})}
    return identify_dates(
        inp.source_cfg,
        row,
        api_fields=api_fields or None,
        page_html=inp.page_html,
        text_head=text_head,
        text_tail=text_tail,
        file_name=inp.file_name,
        fetched_at=inp.fetched_at,
        suspect_block=False,
        limits=limits,
    )


# --- clauses ------------------------------------------------------------------------------------


def _lang(cfg: Mapping[str, Any], source: str) -> str:
    lang = cfg.get("lang")
    if lang in ("ko", "en"):
        return str(lang)
    return "ko" if source in DOMESTIC else "en"


def _summary_problems(problems: Iterable[tuple[str, str]]) -> list[tuple[str, str]]:
    return list(dict.fromkeys(problems))


def parse_document(
    inp: ParseInput,
    *,
    rules: Rules,
    thresholds: Mapping[str, Any],
    kordoc_engine: KordocEngine | None = None,
    kordoc_version: str | None = None,
) -> ParseOutput:
    cfg = inp.source_cfg
    method = choose_method(cfg, inp.doc_row)
    pv = parser_version(rules, inp.doc_row, kordoc=kordoc_version)
    file_sha = inp.file_sha
    fmt = detect_format(inp.data)
    parse_cfg = cfg.get("parse") or {}
    scan_min = int((cfg.get("scan") or {}).get("min_chars_per_page", 50))

    out: AdapterOutput | None
    try:
        out = run_adapter(
            inp.data,
            fmt=fmt,
            kordoc_engine=kordoc_engine,
            scan_min_chars=scan_min,
            content_type=inp.content_type,
            ocr_doc=inp.ocr_doc,
        )
    except AdapterError as e:
        out = None
        LOG.warning("adapter failed for %s/%s: %s: %s", inp.source, inp.doc_id, e.adapter, e.reason)

    dates = final_dates(inp, fmt, out.api_fields if out else None, thresholds)
    fields: dict[str, Any] = dates.date_fields()
    version = collect_core.provisional_version(fields, inp.fetched_at, inp.prior_versions)
    expected = (inp.doc_row or {}).get("expected_clauses")
    extra = list(inp.extra_problems)
    if version.version_basis == VersionBasis.COLLECTION.value:
        extra.append((ReviewKind.COLLECTION_BASIS.value, "collection_date"))

    if out is None:
        quality = evaluate(
            doc_id=inp.doc_id,
            version_id=version.version_id,
            parser_version=pv,
            blocks=[],
            split_result=SplitResult(method, [], rules.method(method).key_stability),
            expected_clauses=expected,
            thresholds=thresholds,
            blocks_ok=False,
            extra_problems=[*extra, (ReviewKind.PARSE_BELOW.value, "adapter_failed")],
        )
        quality.report["schema_ok"]["clauses"] = False
        return ParseOutput(
            pv, method, version.version_id, version.version_basis, version.version_label,
            dates, None, None, quality.report, "failed", quality.problems,
        )  # fmt: skip

    mark_headers(
        out.blocks,
        min_pages=int(thresholds["parse.header_min_pages"])
        if "parse.header_min_pages" in thresholds
        else 3,
        header_patterns=parse_cfg.get("header_patterns") or (),
        footer_patterns=parse_cfg.get("footer_patterns") or (),
    )
    cleanup_blocks(out.blocks, rules)
    dehyphenate(out.blocks)
    method = pick_method(cfg, inp.doc_row, out.blocks, rules)
    if not out.labelled:
        assign_labels(out.blocks, rules.method(method))
    blocks_doc = {
        "schema_version": BLOCKS_SCHEMA_VERSION,
        "doc_id": inp.doc_id,
        "file_sha": file_sha,
        "parser_version": pv,
        "blocks": out.blocks,
    }
    blocks_ok = not schema_errors("blocks.schema.json", blocks_doc)

    api = out.api_fields or {}
    ctx = SplitContext(
        inp.source,
        inp.doc_id,
        out.title,
        out.labelled,
        promulgation_no=api.get("promulgation_no"),
        published_at=api.get("published_at") or dates.published_at,
        effective_at=dates.effective_date or api.get("effective_date"),
    )
    cmp = compared_table(out.blocks, rules, rules.method(method))
    left_out = {*foreign_blocks(out.blocks, rules), *cmp.block_ids}
    res = split([b for b in out.blocks if b["block_id"] not in left_out], method, ctx, rules)
    res.known_block_ids.extend(b["block_id"] for b in out.blocks if b["block_id"] in left_out)
    if blocks_ok and dropped(len(res.drafts), expected, thresholds):
        kept = [b for b in out.blocks if b["block_id"] not in left_out]
        fallback = baseline_split(kept, method, ctx, rules)
        if fallback.drafts:  # nothing to split at all: stays a clause drop, not loaded
            fallback.known_block_ids.extend(
                b["block_id"] for b in out.blocks if b["block_id"] in left_out
            )
            res, method = fallback, BASELINE
    extra.extend(ocr_problems(inp.ocr_doc, out.ocr_pages, thresholds))
    reviewed = rules_reviewed(inp.doc_row, inp.content_hash)

    clauses_doc: dict[str, Any] | None = None
    clauses_ok = not res.invalid_keys and not res.duplicated
    if clauses_ok:
        clauses_doc = build_clauses(
            res.drafts,
            source=inp.source,
            doc_id=inp.doc_id,
            version_id=version.version_id,
            version_basis=version.version_basis,
            published_at=dates.published_at,
            effective_at=dates.effective_date,
            file_sha=file_sha,
            parser_version=pv,
            method=method,
            lang=_lang(cfg, inp.source),
            rules_reviewed=reviewed,
        )
        clauses_ok = not schema_errors("clauses.schema.json", clauses_doc)
        if not clauses_ok:
            extra.append((ReviewKind.PARSE_BELOW.value, "clauses_schema"))
    quality = evaluate(
        doc_id=inp.doc_id,
        version_id=version.version_id,
        parser_version=pv,
        blocks=out.blocks,
        split_result=res,
        expected_clauses=expected,
        thresholds=thresholds,
        scan_pages=out.scan_pages,
        ocr_pages=out.ocr_pages,
        compared_table=cmp.report(),
        blocks_ok=blocks_ok,
        clauses_ok=clauses_ok,
        extra_problems=extra,
    )
    failed = not (quality.report["schema_ok"]["blocks"] and quality.report["schema_ok"]["clauses"])
    status = "failed" if failed else quality.report["verdict"]
    return ParseOutput(
        pv, method, version.version_id, version.version_basis, version.version_label,
        dates, blocks_doc if blocks_ok else None, None if failed else clauses_doc,
        quality.report, status, _summary_problems(quality.problems),
    )  # fmt: skip


def dropped(count: int, expected: int | None, thresholds: Mapping[str, Any]) -> bool:
    """07 7 조항 수 급감: no clause, or fewer than `expected * parse.clause_drop_ratio`."""
    drop = float(thresholds.get("parse.clause_drop_ratio", 0.5))
    return count == 0 or bool(expected and count < expected * drop)


def baseline_split(
    blocks: list[dict[str, Any]], method: str, ctx: SplitContext, rules: Rules
) -> SplitResult:
    """07 15: the general rules after a clause drop. The `numbered` chain is kept if it gives at
    least BASELINE_MIN_NUMBERED clauses with valid, unique keys; otherwise `whole`. The result is
    relabelled `baseline` (`method` is the document's own method, for the log only)."""
    res = split(blocks, "numbered", ctx, rules)
    if res.invalid_keys or res.duplicated or len(res.drafts) < BASELINE_MIN_NUMBERED:
        res = split(blocks, "whole", ctx, rules)
    LOG.info("clause drop with method %s: general rules gave %d clauses", method, len(res.drafts))
    res.method = BASELINE
    return res


def ocr_problems(
    ocr_doc: Mapping[str, Any] | None, ocr_pages: Sequence[int], thresholds: Mapping[str, Any]
) -> list[tuple[str, str]]:
    """`ocr_low_conf` when a Textract page's mean line confidence is below `parse.ocr_conf_min`."""
    if not ocr_doc or not ocr_pages:
        return []
    floor = float(thresholds.get("parse.ocr_conf_min", 80))
    conf = page_confidence(ocr_doc)
    low = [p for p in ocr_pages if p in conf and conf[p] < floor]
    if not low:
        return []
    return [(ReviewKind.OCR_LOW_CONF.value, "pages:" + ",".join(str(p) for p in low))]


def rules_reviewed(doc_row: Mapping[str, Any] | None, content_hash: str | None) -> bool | None:
    """07 14 검토한 판: False when the document row's `reviewed_hash` is not this content hash,
    True when it is, None (field left out) when the row has none or the hash is unknown."""
    reviewed = (doc_row or {}).get("reviewed_hash")
    if not reviewed or not content_hash:
        return None
    return bool(reviewed == content_hash)


def build_clauses(
    drafts: Sequence[Any],
    *,
    source: str,
    doc_id: str,
    version_id: str,
    version_basis: str,
    published_at: str | None,
    effective_at: str | None,
    file_sha: str,
    parser_version: str,
    method: str,
    lang: str,
    rules_reviewed: bool | None = None,
) -> dict[str, Any]:
    clauses = []
    for d in drafts:
        extra = {} if rules_reviewed is None else {"rules_reviewed": rules_reviewed}
        clauses.append(
            {
                "clause_key": d.key,
                "clause_ver_id": ids.make_clause_ver_id(d.key, version_id),
                "source": source,
                "doc_id": doc_id,
                "version_id": version_id,
                "version_basis": version_basis,
                "published_at": published_at,
                "effective_at": effective_at,
                "effective_override": d.effective_override,
                "section_path": list(d.section_path),
                "number": d.number,
                "text": d.text,
                "text_sha": ids.text_sha(d.text, tables=d.tables),
                "tables": list(d.tables),
                "lang": lang,
                "page": d.pages[0] if d.pages else None,
                "file_sha": file_sha,
                "parser_version": parser_version,
                "is_deleted": d.is_deleted,
                **extra,
            }
        )
    return {
        "schema_version": CLAUSES_SCHEMA_VERSION,
        "source": source,
        "doc_id": doc_id,
        "version_id": version_id,
        "file_sha": file_sha,
        "parser_version": parser_version,
        "method": method,
        "clauses": clauses,
    }


def review_lines(
    out: ParseOutput,
    *,
    run_id: str,
    doc_id: str,
    file_sha: str,
    source_url: str | None,
) -> list[dict[str, Any]]:
    """Lines of `staging/review/run_id={run_id}/{doc_id}.{file_sha}.jsonl` (review.item columns;
    Glue inserts them, 07 9 step 5). `id` is stable for the same run / version / kind / reason."""
    lines = []
    for kind, reason in out.problems:
        digest = hashlib.sha256(
            "|".join([run_id, doc_id, file_sha, kind, reason]).encode("utf-8")
        ).hexdigest()
        lines.append(
            {
                "id": "rv-" + digest[:24],
                "kind": kind,
                "doc_id": doc_id,
                "version_id": out.version_id,
                "clause_ver_id": None,
                "reason": reason,
                "evidence": None,
                "run_id": run_id,
                "source_url": source_url,
                "confidence": None,
                "impact": None,
                "payload": {
                    "file_sha": file_sha,
                    "parser_version": out.parser_version,
                    "status": out.status,
                    "target": doc_id + "@" + out.version_id,
                },
            }
        )
    return lines

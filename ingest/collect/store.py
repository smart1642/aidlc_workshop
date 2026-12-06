"""Registry and S3 writes of collect (06-collect-dates.md 6.4 · 7.3 · 8.2, 04-data-model.md 3).

Order per document (D-095 · D-102): read (LATEST strongly consistent, DOC, the VER# items) ->
judge (core.judge) -> exactly one TransactWriteItems in one of three shapes:

- newer version: VER Put (attribute_not_exists) + LATEST Put (absent or older version_ord)
  + close the previous LATEST version's provisional valid_to + RES Put + DOC Put;
- past version (`version_of` rows, or version_ord <= LATEST): VER Put + RES Put + DOC Put;
- no version (UNCHANGED, BLOCKED/NOT_FOUND/ERROR/QUARANTINED, list_page, not_a_regulation):
  LATEST url/etag/last_modified (UNCHANGED regulation) + RES Put + DOC Put.

A cancellation whose failed conditions are the VER Put (the same version already exists)
and, in the newer shape, the LATEST Put that already points to it, is a duplicate: RES and DOC
are written again and the row points to that version. Any other cancellation (LATEST race
included) writes RES and DOC only, as ERROR(registry_conflict).
Writes go through rqa_common ports only (Registry, ObjectStore).
"""

from __future__ import annotations

import contextlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

from rqa_common import s3keys
from rqa_common.config import bundle_path
from rqa_common.enums import CollectStatus, DocStatus, Kind, pick_check_needed
from rqa_common.errors import InvalidError
from rqa_common.ports import ObjectStore, Registry, TransactionCanceled

from .core import (
    VALID_TO_OPEN,
    VERSIONED_KINDS,
    Prior,
    ProvisionalVersion,
    R,
)

CCF = "ConditionalCheckFailed"
DATE_FIELDS = ("enacted_date", "effective_date", "revised_date", "published_at", "version_label")


def iso_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def doc_pk(source: str, doc_id: str) -> str:
    return "DOC#" + source + "#" + doc_id


def ver_sk(version_id: str, content_hash: str) -> str:
    return "VER#" + version_id + "#" + content_hash


def res_sk(run_id: str, site_code: str) -> str:
    return "RES#" + run_id + "#" + site_code


# --- contract checks before writing (05-contracts.md 1.1 "쓰는 쪽") ------------------------------


@lru_cache(maxsize=8)
def _validator(schema_file: str) -> Any:
    import jsonschema

    schema = json.loads(bundle_path("contracts/" + schema_file).read_text(encoding="utf-8"))
    return jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())


def check_contract(schema_file: str, data: Any) -> None:
    """Raise InvalidError listing the schema errors of `data` (writers check before writing)."""
    errors = [
        "/".join(map(str, e.absolute_path)) + ": " + e.message
        for e in _validator(schema_file).iter_errors(data)
    ]
    if errors:
        raise InvalidError(schema_file + " check failed", hint="; ".join(errors)[:500])


# --- one document's record --------------------------------------------------------------------


@dataclass
class Record:
    """Everything the registry write of one input row needs (built by the download step)."""

    run_id: str
    source: str
    doc_id: str
    site_code: str
    url: str
    kind: str
    status: str
    reason: str = ""
    title: str = ""
    trust: str = ""
    doc_status: str = DocStatus.FINAL.value
    source_url: str = ""
    fetched_at: str = field(default_factory=iso_now)
    file_sha: str | None = None
    content_hash: str | None = None
    hash_basis: str | None = None
    hash_norm_version: str | None = None
    s3_key: str | None = None
    meta_key: str | None = None
    etag: str | None = None
    last_modified: str | None = None
    ai_assisted: bool = False
    version: ProvisionalVersion | None = None
    dates: dict[str, Any] = field(default_factory=dict)  # DateResult fields + dates_sig
    check_codes: list[str] = field(default_factory=list)
    linked_sk: str = ""
    same_version: Mapping[str, Any] | None = None
    # [2차] Q02 (06 14.2)
    text_chars: int | None = None  # body text length (shrink rule); None for a scan / no text
    fmt: str | None = None  # the `formats` value of the body
    size_bytes: int | None = None  # body size (size.drop_ratio warning)
    file_id: str | None = None  # agency file ID of a hub attachment -> ATT#{file_id}
    doc_extra: dict[str, Any] = field(default_factory=dict)  # DOC attributes (pending_review)
    # [2차] Q04 (06 14.1): not_due / deferred rows leave last_checked_at and last_status alone
    keep_checked: bool = False

    @property
    def pk(self) -> str:
        return doc_pk(self.source, self.doc_id)

    @property
    def check_needed(self) -> str:
        return pick_check_needed(self.check_codes)

    @property
    def versioned(self) -> bool:
        return self.kind in VERSIONED_KINDS and self.status in (
            CollectStatus.NEW.value,
            CollectStatus.CHANGED.value,
        )


def _date_values(dates: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "enacted_date": dates.get("enacted_date") or "",
        "effective_date": dates.get("effective_date") or "",
        "revised_date": dates.get("revised_date") or "",
        "date_basis": dates.get("date_basis") or "",
        "date_snippet": dates.get("date_snippet") or "",
        "confidence": dates.get("confidence"),
    }


def res_item(rec: Record, *, linked: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """RES#{run_id}#{site_code} (04-data-model.md 3.3 + `reason`). Dates from the version."""
    has_version = bool(rec.linked_sk)
    src = linked if linked is not None else rec.dates
    dates = _date_values(src) if has_version else _date_values({})
    if not has_version:
        dates["confidence"] = None
    return {
        "PK": rec.pk,
        "SK": res_sk(rec.run_id, rec.site_code),
        "site_code": rec.site_code,
        "url": rec.url,
        "kind": rec.kind,
        "version_name": (src.get("version_label") or "") if has_version else "",
        **dates,
        "row_status": rec.status,
        "reason": rec.reason,
        "reason_summary": "",
        "reason_quote": "",
        "source_url": rec.source_url,
        "check_needed": rec.check_needed,
        "check_codes": list(rec.check_codes),
        "linked_sk": rec.linked_sk,
        "res_run_id": rec.run_id,
        "fetched_at": rec.fetched_at,
    }


def doc_item(rec: Record, prior_doc: Mapping[str, Any] | None) -> dict[str, Any]:
    """DOC item: the prior one + this run's status (comparison values only for unversioned)."""
    item = dict(prior_doc or {})
    item.update(
        PK=rec.pk,
        SK="DOC",
        title=rec.title or item.get("title", ""),
        kind=rec.kind if rec.kind != Kind.VERSION_OF.value else item.get("kind", "regulation"),
        trust=rec.trust or item.get("trust", ""),
        last_status=rec.status,
        last_checked_at=rec.fetched_at,
        last_run_id=rec.run_id,
    )
    if rec.keep_checked:  # Q04: not fetched this run (not_due / deferred); "" = never checked
        prev = prior_doc or {}
        item["last_checked_at"] = prev.get("last_checked_at") or ""
        item["last_status"] = prev.get("last_status") or rec.status
    keys = list(item.get("source_keys") or [])
    if rec.site_code not in keys:
        keys.append(rec.site_code)
    item["source_keys"] = keys
    unversioned = rec.kind not in VERSIONED_KINDS
    if unversioned and rec.file_sha and rec.status in ("NEW", "CHANGED", "UNCHANGED"):
        item.update(
            content_hash=rec.content_hash,
            last_file_sha=rec.file_sha,
            etag=rec.etag,
            last_modified=rec.last_modified,
            hash_basis=rec.hash_basis,
            hash_norm_version=rec.hash_norm_version,
        )
    item.update(rec.doc_extra)
    if rec.versioned and rec.dates.get("repealed_date"):
        item["doc_status"] = DocStatus.WITHDRAWN.value
    elif rec.versioned:
        item["doc_status"] = rec.doc_status
    return item


def ver_item(rec: Record) -> dict[str, Any]:
    """VER# item of a new version (04-data-model.md 3.2) with the provisional window."""
    v = rec.version
    if v is None or rec.content_hash is None:
        raise InvalidError("a version needs a provisional version and a content hash")
    repealed = rec.dates.get("repealed_date")
    return {
        "PK": rec.pk,
        "SK": ver_sk(v.version_id, rec.content_hash),
        "source": rec.source,
        "doc_id": rec.doc_id,
        "file_sha": rec.file_sha,
        "content_hash": rec.content_hash,
        "version_id": v.version_id,
        "version_basis": v.version_basis,
        "version_label": rec.dates.get("version_label") or v.version_label or "",
        "version_ord": v.ord,
        "doc_status": rec.doc_status,
        "status": rec.status,
        "valid_from": v.valid_from,
        "valid_to": int(str(repealed).replace("-", "")) if repealed else VALID_TO_OPEN,
        "url": rec.source_url or rec.url,
        "etag": rec.etag,
        "last_modified": rec.last_modified,
        "s3_key": rec.s3_key,
        "meta_key": rec.meta_key,
        "run_id": rec.run_id,
        "fetched_at": rec.fetched_at,
        "kind": Kind.REGULATION.value,
        "trust": rec.trust,
        "ai_assisted": rec.ai_assisted,
        **_date_values(rec.dates),
        "published_at": rec.dates.get("published_at") or "",
        "check_needed": rec.check_needed,
        "check_codes": list(rec.check_codes),
        "hash_basis": rec.hash_basis,
        "hash_norm_version": rec.hash_norm_version,
        "dates_sig": rec.dates.get("dates_sig", ""),
        "repealed_date": repealed or "",
        "reason_summary": "",
        "reason_quote": "",
        "source_keys": [rec.site_code],
        **_body_values(rec),
    }


def _body_values(rec: Record) -> dict[str, Any]:
    """`text_chars` · `fmt` · `bytes` of the body (Q02 shrink rule and size warning)."""
    values: dict[str, Any] = {"fmt": rec.fmt, "bytes": rec.size_bytes}
    if rec.text_chars is not None:
        values["text_chars"] = rec.text_chars
    return {k: v for k, v in values.items() if v is not None}


def latest_item(rec: Record, ver: Mapping[str, Any]) -> dict[str, Any]:
    status = DocStatus.WITHDRAWN.value if rec.dates.get("repealed_date") else rec.doc_status
    return {
        "PK": rec.pk,
        "SK": "LATEST",
        "ver_sk": ver["SK"],
        "version_id": ver["version_id"],
        "version_ord": ver["version_ord"],
        "content_hash": ver["content_hash"],
        "file_sha": ver["file_sha"],
        "etag": ver["etag"],
        "last_modified": ver["last_modified"],
        "url": ver["url"],
        "valid_from": ver["valid_from"],
        "doc_status": status,
        "run_id": rec.run_id,
        "updated_at": rec.fetched_at,
        "hash_basis": ver["hash_basis"],
        "hash_norm_version": ver["hash_norm_version"],
        **{k: ver[k] for k in BODY_KEYS if ver.get(k) is not None},
    }


BODY_KEYS = ("text_chars", "fmt", "bytes")


def reverted_latest(rec: Record, ver: Mapping[str, Any], cur_ver_sk: str) -> dict[str, Any]:
    """LATEST back to a past version (06 14.2 `reverted`): only if LATEST did not move."""
    item = {
        "PK": rec.pk,
        "SK": "LATEST",
        "ver_sk": ver["SK"],
        "run_id": rec.run_id,
        "updated_at": rec.fetched_at,
        "url": rec.source_url or ver.get("url") or rec.url,
        "etag": rec.etag,
        "last_modified": rec.last_modified,
        "doc_status": ver.get("doc_status") or DocStatus.FINAL.value,
    }
    for key in (
        "version_id",
        "version_ord",
        "content_hash",
        "file_sha",
        "valid_from",
        "hash_basis",
        "hash_norm_version",
        *BODY_KEYS,
    ):
        if ver.get(key) is not None:
            item[key] = ver[key]
    return {
        "Put": {
            "Item": item,
            "ConditionExpression": "ver_sk = :cur",
            "ExpressionAttributeValues": {":cur": cur_ver_sk},
        }
    }


def att_item(rec: Record) -> dict[str, Any]:
    """ATT#{file_id}: an attachment already received points to its version (14.2)."""
    return {
        "PK": rec.pk,
        "SK": "ATT#" + str(rec.file_id),
        "file_id": rec.file_id,
        "ver_sk": rec.linked_sk,
        "file_sha": rec.file_sha,
        "url": rec.source_url or rec.url,
        "run_id": rec.run_id,
        "updated_at": rec.fetched_at,
    }


@dataclass
class Plan:
    shape: str  # newer · past · none
    ops: list[dict[str, Any]]
    ver: dict[str, Any] | None = None


def plan_write(rec: Record, prior: Prior) -> Plan:
    """The one transaction of 7.3 for this record (pure)."""
    tail: list[dict[str, Any]] = []
    if rec.versioned:
        ver = ver_item(rec)
        rec.linked_sk = ver["SK"]
        tail = [{"Put": {"Item": res_item(rec)}}, {"Put": {"Item": doc_item(rec, prior.doc)}}]
        if rec.file_id:
            tail.append({"Put": {"Item": att_item(rec)}})
        ver_put = {"Put": {"Item": ver, "ConditionExpression": "attribute_not_exists(SK)"}}
        latest = prior.latest
        newer = rec.kind == Kind.REGULATION.value and (
            latest is None or int(ver["version_ord"]) > int(latest.get("version_ord", 0))
        )
        if not newer:
            return Plan("past", [ver_put, *tail], ver)
        ops = [
            ver_put,
            {
                "Put": {
                    "Item": latest_item(rec, ver),
                    "ConditionExpression": "attribute_not_exists(SK) OR version_ord < :new",
                    "ExpressionAttributeValues": {":new": ver["version_ord"]},
                }
            },
        ]
        if latest and latest.get("ver_sk"):
            ops.append(
                {
                    "Update": {
                        "Key": {"PK": rec.pk, "SK": latest["ver_sk"]},
                        "UpdateExpression": "SET valid_to = :to",
                        "ConditionExpression": "attribute_exists(SK)",
                        "ExpressionAttributeValues": {":to": rec.version.date_int},  # type: ignore[union-attr]
                    }
                }
            )
        return Plan("newer", [*ops, *tail], ver)
    ops: list[dict[str, Any]] = []
    linked = None
    if rec.status == CollectStatus.UNCHANGED.value and rec.kind in VERSIONED_KINDS:
        linked = dict(rec.same_version or {})
        rec.linked_sk = str(linked.get("SK") or "")
        reverted = rec.reason == R.REVERTED and bool(rec.linked_sk)
        if rec.kind == Kind.REGULATION.value and prior.latest and reverted:
            ops.append(reverted_latest(rec, linked, str(prior.latest.get("ver_sk"))))
        elif rec.kind == Kind.REGULATION.value and prior.latest and rec.file_sha:
            values = {":u": rec.source_url or rec.url, ":e": rec.etag, ":m": rec.last_modified}
            expr = "SET #u = :u, etag = :e, last_modified = :m"
            for key, value in _body_values(rec).items():  # Q02: lengths of a pre-Q02 LATEST
                values[":" + key] = value
                expr += ", #" + key + " = :" + key
            ops.append(
                {
                    "Update": {
                        "Key": {"PK": rec.pk, "SK": "LATEST"},
                        "UpdateExpression": expr,
                        "ConditionExpression": "attribute_exists(SK)",
                        "ExpressionAttributeNames": {
                            "#u": "url",
                            **{"#" + k: k for k in _body_values(rec)},
                        },
                        "ExpressionAttributeValues": values,
                    }
                }
            )
        sig = rec.dates.get("dates_sig")
        if rec.linked_sk and sig and linked.get("dates_sig") not in (None, sig):
            # 7.2: the date signature changed -> recompute the dates of the stored version
            values = {**_date_values(rec.dates), "dates_sig": sig}
            values["version_label"] = rec.dates.get("version_label") or ""
            names = {"#" + k: k for k in values}
            ops.append(
                {
                    "Update": {
                        "Key": {"PK": rec.pk, "SK": rec.linked_sk},
                        "UpdateExpression": "SET "
                        + ", ".join("#" + k + " = :" + k for k in values),
                        "ConditionExpression": "attribute_exists(SK)",
                        "ExpressionAttributeNames": names,
                        "ExpressionAttributeValues": {":" + k: v for k, v in values.items()},
                    }
                }
            )
            linked.update(values)
    ops += [
        {"Put": {"Item": res_item(rec, linked=linked)}},
        {"Put": {"Item": doc_item(rec, prior.doc)}},
    ]
    if rec.file_id and rec.linked_sk:
        ops.append({"Put": {"Item": att_item(rec)}})
    return Plan("none", ops)


class Store:
    """S3 + registry writer of one run (download, finalize, manual_put share it)."""

    def __init__(self, registry: Registry, objects: ObjectStore) -> None:
        self.registry = registry
        self.objects = objects

    # --- reads ----------------------------------------------------------------------------------

    def prior(self, source: str, doc_id: str) -> Prior:
        pk = doc_pk(source, doc_id)
        return Prior(
            latest=self.registry.get(pk, "LATEST"),
            doc=self.registry.get(pk, "DOC"),
            versions=self.registry.query(pk, "VER#"),
        )

    # --- S3 ------------------------------------------------------------------------------------

    def put_raw(
        self, source: str, doc_id: str, file_sha: str, ext: str, data: bytes, mime: str
    ) -> str:
        """raw/{source}/{doc_id}/{file_sha}.{ext}: never overwritten (same file = same key)."""
        key = s3keys.raw_key(source, doc_id, file_sha, ext)
        if not self.objects.exists(key):
            self.objects.put(key, data, content_type=mime)
        return key

    def put_meta(self, source: str, doc_id: str, file_sha: str, meta: Mapping[str, Any]) -> str:
        check_contract("raw_meta.schema.json", meta)
        key = s3keys.raw_meta_key(source, doc_id, file_sha)
        self.objects.put(key, _json(meta), content_type="application/json")
        return key

    def put_quarantine(
        self,
        run_id: str,
        source: str,
        doc_id: str,
        file_sha: str | None,
        ext: str,
        data: bytes | None,
        why: Mapping[str, Any],
    ) -> str:
        """raw/_quarantine/{run_id}/{source}/{doc_id}/{file_sha}.{ext} + .reason.json."""
        base = s3keys.quarantine_prefix(run_id) + source + "/" + doc_id + "/"
        name = file_sha or "no-file"
        if data is not None and file_sha:
            self.objects.put(base + name + ext, data, content_type="application/octet-stream")
        key = base + name + ".reason.json"
        self.objects.put(key, _json(why), content_type="application/json")
        return key

    def put_checked_json(self, schema_file: str, key: str, data: Any) -> str:
        check_contract(schema_file, data)
        return self.put_json(key, data)

    def put_json(self, key: str, data: Any) -> str:
        self.objects.put(key, _json(data), content_type="application/json")
        return key

    def get_json(self, key: str) -> Any:
        return json.loads(self.objects.get(key).decode("utf-8"))

    # --- registry ------------------------------------------------------------------------------

    def record(self, rec: Record, prior: Prior) -> Record:
        """Write one row (7.3). Returns the record as finally written (status may change)."""
        plan = plan_write(rec, prior)
        try:
            self.registry.transact(plan.ops)
            return rec
        except TransactionCanceled as e:
            failed = {i for i, r in enumerate(e.reasons) if r is not None}
            # VER Put failed: the version exists. In the newer shape the LATEST Put (op 1) then
            # fails too when LATEST already points to it; that is still a duplicate.
            dup_ops = {0, 1} if plan.shape == "newer" else {0}
            if plan.ver is not None and e.reasons[0] == CCF and failed <= dup_ops:
                rec.status = CollectStatus.UNCHANGED.value  # the same version already exists
                rec.linked_sk = plan.ver["SK"]
                linked = self.registry.get(rec.pk, rec.linked_sk) or plan.ver
                ops = [
                    {"Put": {"Item": res_item(rec, linked=linked)}},
                    {"Put": {"Item": doc_item(rec, prior.doc)}},
                ]
            else:
                rec.status, rec.reason, rec.linked_sk = (
                    CollectStatus.ERROR.value,
                    R.REGISTRY_CONFLICT,
                    "",
                )
                rec.check_codes = [
                    c for c in rec.check_codes if c in ("crawl_suspect", "list_page")
                ]
                ops = [
                    {"Put": {"Item": res_item(rec)}},
                    {"Put": {"Item": doc_item(rec, prior.doc)}},
                ]
            self.registry.transact(ops)
            return rec

    def write_run(self, run_id: str, meta: Mapping[str, Any], *, update_latest: bool) -> None:
        """RUN#{run_id}/META, then RUN/LATEST when the run did not fail (04 3.3 · 3.5)."""
        self.registry.transact([{"Put": {"Item": {"PK": "RUN#" + run_id, "SK": "META", **meta}}}])
        if not update_latest:
            return
        with contextlib.suppress(TransactionCanceled):  # a later run is already LATEST
            self.registry.transact(
                [
                    {
                        "Put": {
                            "Item": {
                                "PK": "RUN",
                                "SK": "LATEST",
                                "run_id": run_id,
                                "started_at": meta.get("started_at", ""),
                            },
                            "ConditionExpression": "attribute_not_exists(PK) OR started_at < :new",
                            "ExpressionAttributeValues": {":new": meta.get("started_at", "")},
                        }
                    }
                ]
            )

    def claim_run(self, run_id: str, meta: Mapping[str, Any]) -> bool:
        """RUN#{run_id}/META with attribute_not_exists (manual_put's next free run_id)."""
        try:
            self.registry.transact(
                [
                    {
                        "Put": {
                            "Item": {"PK": "RUN#" + run_id, "SK": "META", **meta},
                            "ConditionExpression": "attribute_not_exists(PK)",
                        }
                    }
                ]
            )
            return True
        except TransactionCanceled:
            return False

    def write_manifest(self, manifest: Mapping[str, Any]) -> str:
        check_contract("manifest.schema.json", manifest)
        return self.put_json(s3keys.manifest_key(str(manifest["run_id"])), manifest)


def _json(data: Any) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8")


def manifest_items(results: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """6.4: NEW/CHANGED versioned rows only; a `version_of` row goes as its parent's regulation."""
    keys = (
        "source",
        "doc_id",
        "url",
        "s3_key",
        "meta_key",
        "mime",
        "file_sha",
        "content_hash",
        "prev_content_hash",
        "change_type",
        "version_id_provisional",
        "version_basis_provisional",
        "action",
        "doc_status",
        "needs_ocr",
        "ai_assisted",
        "kind",
        "trust",
        "status",
        "title",
        "doc_type",
        "lang",
        "issuer",
    )
    out = []
    for r in results:
        if r.get("status") not in ("NEW", "CHANGED") or r.get("kind") not in VERSIONED_KINDS:
            continue
        item = {k: r[k] for k in keys if r.get(k) is not None}
        item.update(kind=Kind.REGULATION.value, change_type=r["status"], action="ingest")
        out.append(item)
    return out

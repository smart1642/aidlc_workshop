"""ingest/collect/store.py on moto: the three transaction shapes and cancellations (06 7.3)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest

pytest.importorskip("moto")

from ingest.collect import core
from ingest.collect.store import (
    Record,
    Store,
    check_contract,
    manifest_items,
    plan_write,
)
from rqa_common.adapters.dynamodb import DynamoRegistry
from rqa_common.adapters.s3 import S3ObjectStore
from rqa_common.errors import InvalidError
from tests.unit.helpers import EXAMPLES, load_json
from tests.unit.moto_aws import data_stack

DAY1 = datetime(2026, 12, 4, 1, tzinfo=UTC)
DAY2 = datetime(2026, 12, 5, 1, tzinfo=UTC)


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch, repo_root: Any) -> Iterator[Store]:
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(repo_root))
    with data_stack(monkeypatch):
        yield Store(DynamoRegistry(), S3ObjectStore())


def rec(
    store: Store,
    chash: str,
    *,
    when: datetime = DAY1,
    kind: str = "regulation",
    doc_id: str = "DOC-A",
    site: str = "PUB-FDA-001",
    run: str = "collect-2026-12-04",
    dates: dict[str, Any] | None = None,
) -> tuple[Record, core.Prior]:
    prior = store.prior("FDA", doc_id)
    fsha = "f" + chash
    j = core.judge(kind, fsha, chash, prior)
    r = Record(
        run_id=run,
        source="FDA",
        doc_id=doc_id,
        site_code=site,
        url="https://x/a",
        kind=kind,
        status=j.status,
        title="t",
        trust="web_official",
        file_sha=fsha,
        content_hash=chash,
        hash_basis="text",
        hash_norm_version="n1",
        source_url="https://x/a.pdf",
        fetched_at=when.isoformat(),
        dates={"date_basis": "collection", "confidence": 0.3, "dates_sig": "s1", **(dates or {})},
        check_codes=["pattern_missing"],
        same_version=j.same_version,
    )
    if r.versioned:
        r.version = core.provisional_version(r.dates, when, prior.versions)
    return r, prior


def test_new_then_unchanged_then_changed(store: Store) -> None:
    r, p = rec(store, "c1")
    assert plan_write(r, p).shape == "newer"
    out = store.record(*rec(store, "c1"))
    assert out.status == "NEW"
    reg = store.registry
    latest = reg.get("DOC#FDA#DOC-A", "LATEST")
    assert latest is not None
    assert (latest["version_id"], latest["version_ord"]) == ("2026-12-04", 20261204001)
    ver = reg.get("DOC#FDA#DOC-A", latest["ver_sk"])
    assert ver is not None
    assert (ver["valid_from"], ver["valid_to"], ver["status"]) == (10000101, 99991231, "NEW")
    res = reg.get("DOC#FDA#DOC-A", "RES#collect-2026-12-04#PUB-FDA-001")
    assert res is not None
    assert (res["row_status"], res["linked_sk"], res["check_needed"]) == (
        "NEW",
        latest["ver_sk"],
        "pattern_missing",
    )

    again = store.record(*rec(store, "c1", run="collect-2026-12-05"))
    assert again.status == "UNCHANGED"
    assert len(reg.query("DOC#FDA#DOC-A", "VER#")) == 1  # second run: no new version

    changed = store.record(*rec(store, "c2", when=DAY2, run="collect-2026-12-05-2"))
    assert changed.status == "CHANGED"
    vers = {v["version_id"]: v for v in reg.query("DOC#FDA#DOC-A", "VER#")}
    assert set(vers) == {"2026-12-04", "2026-12-05"}
    assert vers["2026-12-04"]["valid_to"] == 20261205  # previous LATEST version closed
    latest2 = reg.get("DOC#FDA#DOC-A", "LATEST")
    assert latest2 is not None
    assert latest2["version_id"] == "2026-12-05"
    doc = reg.get("DOC#FDA#DOC-A", "DOC")
    assert doc is not None
    assert (doc["last_status"], doc["source_keys"], doc["doc_status"]) == (
        "CHANGED",
        ["PUB-FDA-001"],
        "final",
    )


def test_same_date_other_hash_gets_r2(store: Store) -> None:
    store.record(*rec(store, "c1"))
    r, p = rec(store, "c2")
    assert r.version is not None
    assert r.version.version_id == "2026-12-04.r2"
    store.record(r, p)
    latest = store.registry.get("DOC#FDA#DOC-A", "LATEST")
    assert latest is not None
    assert latest["version_ord"] == 20261204002


def test_version_of_row_is_a_past_version_of_the_parent(store: Store) -> None:
    store.record(*rec(store, "c1", when=DAY2))
    r, p = rec(store, "c0", kind="version_of", site="PUB-FDA-002")
    assert plan_write(r, p).shape == "past"
    store.record(r, p)
    latest = store.registry.get("DOC#FDA#DOC-A", "LATEST")
    assert latest is not None
    assert latest["version_id"] == "2026-12-05"  # LATEST untouched
    assert len(store.registry.query("DOC#FDA#DOC-A", "VER#")) == 2
    again = store.record(*rec(store, "c0", kind="version_of", site="PUB-FDA-002", run="r-2"))
    assert again.status == "UNCHANGED"
    assert again.linked_sk.endswith("#c0")


def test_duplicate_version_is_not_an_error(store: Store) -> None:
    r1, p1 = rec(store, "c1")
    r2, p2 = rec(store, "c1", site="PUB-FDA-009")  # both read before either wrote
    store.record(r1, p1)
    out = store.record(r2, p2)
    assert out.status == "UNCHANGED"
    assert out.linked_sk == r1.linked_sk
    res = store.registry.get("DOC#FDA#DOC-A", "RES#collect-2026-12-04#PUB-FDA-009")
    assert res is not None
    assert res["row_status"] == "UNCHANGED"


def test_latest_race_is_registry_conflict(store: Store) -> None:
    r1, p1 = rec(store, "c1", when=DAY2)
    r2, p2 = rec(store, "c2", site="PUB-FDA-009")  # older date, read before r1 wrote
    store.record(r1, p1)
    out = store.record(r2, p2)
    assert (out.status, out.reason, out.linked_sk) == ("ERROR", "registry_conflict", "")
    assert len(store.registry.query("DOC#FDA#DOC-A", "VER#")) == 1
    res = store.registry.get("DOC#FDA#DOC-A", "RES#collect-2026-12-04#PUB-FDA-009")
    assert res is not None
    assert (res["row_status"], res["check_needed"], res["effective_date"]) == ("ERROR", "", "")


def test_unversioned_rows_compare_on_the_doc_item(store: Store) -> None:
    out = store.record(*rec(store, "c1", kind="list_page", doc_id="PUB-EMA-001"))
    assert out.status == "NEW"
    assert store.registry.query("DOC#FDA#PUB-EMA-001", "VER#") == []
    doc = store.registry.get("DOC#FDA#PUB-EMA-001", "DOC")
    assert doc is not None
    assert (doc["content_hash"], doc["last_file_sha"], doc["kind"]) == ("c1", "fc1", "list_page")
    blocked, prior = rec(store, "c1", kind="list_page", doc_id="PUB-EMA-001", run="r-2")
    blocked.status, blocked.reason, blocked.file_sha = "BLOCKED", "http_403", None
    store.record(blocked, prior)
    doc2 = store.registry.get("DOC#FDA#PUB-EMA-001", "DOC")
    assert doc2 is not None
    assert (doc2["last_status"], doc2["content_hash"]) == ("BLOCKED", "c1")  # kept for next run
    assert rec(store, "c1", kind="list_page", doc_id="PUB-EMA-001")[0].status == "UNCHANGED"


def test_dates_signature_change_recomputes_the_stored_version(store: Store) -> None:
    store.record(*rec(store, "c1"))
    r, p = rec(
        store,
        "c1",
        run="r-2",
        dates={
            "dates_sig": "s2",
            "effective_date": "2024-08-01",
            "date_basis": "text_effective",
            "confidence": 0.95,
        },
    )
    assert r.status == "UNCHANGED"
    store.record(r, p)
    ver = store.registry.get("DOC#FDA#DOC-A", r.linked_sk)
    assert ver is not None
    assert (ver["dates_sig"], ver["effective_date"], ver["confidence"]) == (
        "s2",
        "2024-08-01",
        0.95,
    )
    res = store.registry.get("DOC#FDA#DOC-A", "RES#r-2#PUB-FDA-001")
    assert res is not None
    assert res["effective_date"] == "2024-08-01"
    assert len(store.registry.query("DOC#FDA#DOC-A", "VER#")) == 1


def test_repealed_version_closes_window_and_withdraws_the_document(store: Store) -> None:
    store.record(*rec(store, "c1", dates={"repealed_date": "2025-01-31"}))
    latest = store.registry.get("DOC#FDA#DOC-A", "LATEST")
    doc = store.registry.get("DOC#FDA#DOC-A", "DOC")
    assert latest is not None
    assert doc is not None
    ver = store.registry.get("DOC#FDA#DOC-A", latest["ver_sk"])
    assert ver is not None
    assert (ver["doc_status"], ver["valid_to"]) == ("final", 20250131)
    assert latest["doc_status"] == doc["doc_status"] == "withdrawn"


def test_s3_writes_and_contract_checks(store: Store) -> None:
    key = store.put_raw("FDA", "DOC-A", "a" * 64, ".pdf", b"%PDF-1", "application/pdf")
    assert key == "raw/FDA/DOC-A/" + "a" * 64 + ".pdf"
    store.put_raw("FDA", "DOC-A", "a" * 64, ".pdf", b"other", "application/pdf")
    assert store.objects.get(key) == b"%PDF-1"  # never overwritten
    meta = load_json(EXAMPLES / "raw_meta.json")
    mkey = store.put_meta("FDA", "DOC-A", "a" * 64, meta)
    assert store.get_json(mkey) == meta
    with pytest.raises(InvalidError, match="raw_meta"):
        store.put_meta("FDA", "DOC-A", "a" * 64, {"url": "x"})
    q = store.put_quarantine(
        "collect-2026-12-04", "FDA", "DOC-A", "b" * 64, ".pdf", b"x", {"reason": "size"}
    )
    assert q == "raw/_quarantine/collect-2026-12-04/FDA/DOC-A/" + "b" * 64 + ".reason.json"
    assert store.objects.exists(q.replace(".reason.json", ".pdf"))
    q2 = store.put_quarantine(
        "collect-2026-12-04", "FDA", "DOC-A", None, ".pdf", None, {"reason": "domain"}
    )
    assert q2.endswith("/no-file.reason.json")
    manifest = load_json(EXAMPLES / "manifest.json")
    assert store.write_manifest(manifest) == "manifests/collect-2026-12-10.json"
    with pytest.raises(InvalidError):
        store.write_manifest({**manifest, "trigger": "nope"})
    check_contract("manifest.schema.json", manifest)


def test_run_meta_latest_and_claim(store: Store) -> None:
    store.write_run(
        "collect-2026-12-05", {"started_at": "2026-12-05T01:00:00Z"}, update_latest=True
    )
    store.write_run(
        "collect-2026-12-04", {"started_at": "2026-12-04T01:00:00Z"}, update_latest=True
    )
    store.write_run(
        "collect-2026-12-06", {"started_at": "2026-12-06T01:00:00Z"}, update_latest=False
    )
    latest = store.registry.get("RUN", "LATEST")
    assert latest is not None
    assert latest["run_id"] == "collect-2026-12-05"  # older and failed runs do not move it
    assert store.claim_run("collect-2026-12-07", {"trigger": "manual"})
    assert not store.claim_run("collect-2026-12-07", {"trigger": "manual"})


def test_manifest_items_keep_new_changed_versioned_rows_only() -> None:
    base = {
        "source": "FDA",
        "doc_id": "D",
        "s3_key": "k",
        "file_sha": "f",
        "title": "T",
        "lang": "en",
        "issuer": "FDA",
        "doc_type": "guidance",
        "trust": "web_official",
    }
    rows = [
        {**base, "status": "NEW", "kind": "regulation"},
        {**base, "status": "CHANGED", "kind": "version_of", "doc_id": "PARENT"},
        {**base, "status": "UNCHANGED", "kind": "regulation"},
        {**base, "status": "NEW", "kind": "list_page"},
        {**base, "status": "BLOCKED", "kind": "regulation"},
    ]
    items = manifest_items(rows)
    assert [(i["doc_id"], i["kind"], i["change_type"]) for i in items] == [
        ("D", "regulation", "NEW"),
        ("PARENT", "regulation", "CHANGED"),
    ]
    assert items[0]["action"] == "ingest"
    check_contract(
        "manifest.schema.json",
        {
            "schema_version": "1.1",
            "run_id": "collect-2026-12-04",
            "trigger": "manual",
            "items": items,
        },
    )


def test_version_needs_hash_and_version() -> None:
    from ingest.collect.store import ver_item

    with pytest.raises(InvalidError):
        ver_item(
            Record(
                run_id="r",
                source="FDA",
                doc_id="D",
                site_code="S",
                url="u",
                kind="regulation",
                status="NEW",
            )
        )

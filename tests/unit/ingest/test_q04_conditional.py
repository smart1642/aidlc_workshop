"""Q04 conditional requests (06-collect-dates.md 14.1, D-103): If-None-Match / If-Modified-Since
from LATEST (regulation) or DOC (pages), 304 -> UNCHANGED(not_modified), never for version_of
rows or backfill runs."""

from __future__ import annotations

from typing import Any

import pytest

pytest.importorskip("moto")

from ingest.collect import conditional
from ingest.collect.handlers.deps import Deps
from tests.unit.ingest import fake_cfg as f
from tests.unit.ingest.flow import DAY2, PDF_A, PDF_B, run_all

RUN1 = "collect-2026-12-04"
RUN2 = "collect-2026-12-05"
PLAIN = "https://" + f.HOST + "/plain.pdf"
LIST = "https://" + f.HOST + "/list"


def _headers_of(deps: Deps, url: str) -> list[dict[str, str]]:
    return [h for u, h in deps.transport.calls if u == url]  # type: ignore[attr-defined]


def _second_run(deps: Deps) -> dict[str, dict[str, Any]]:
    run_all(deps, RUN1)
    deps.transport.calls.clear()  # type: ignore[attr-defined]
    deps.clock.moment = DAY2  # type: ignore[attr-defined]
    return run_all(deps, RUN2)[1]


def test_304_is_unchanged_without_a_new_version(deps: Deps) -> None:
    results = _second_run(deps)
    row = results["PUB-FDA-001"]
    assert (row["status"], row["reason"]) == ("UNCHANGED", "not_modified")
    assert row["file_sha"] is None  # nothing was downloaded
    assert _headers_of(deps, PLAIN)[-1]["If-None-Match"] == '"a1"'
    pk = "DOC#FDA#PUB-FDA-001"
    res = deps.store.registry.get(pk, "RES#" + RUN2 + "#PUB-FDA-001")
    latest = deps.store.registry.get(pk, "LATEST")
    assert res is not None
    assert latest is not None
    assert res["row_status"] == "UNCHANGED"
    assert res["linked_sk"] == latest["ver_sk"]  # dates come from the stored version
    assert res["date_basis"]  # copied from the version, not empty
    assert len(deps.store.registry.query(pk, "VER#")) == 1
    doc = deps.store.registry.get(pk, "DOC")
    assert doc is not None
    assert doc["last_run_id"] == RUN2


def test_changed_etag_downloads_and_judges_by_hash(deps: Deps) -> None:
    run_all(deps, RUN1)
    deps.transport.add(PLAIN, PDF_B, content_type="application/pdf", etag='"b2"')  # type: ignore[attr-defined]
    deps.clock.moment = DAY2  # type: ignore[attr-defined]
    results = run_all(deps, RUN2)[1]
    assert results["PUB-FDA-001"]["status"] == "CHANGED"
    assert results["PUB-FDA-001"]["reason"] == ""


def test_same_bytes_new_etag_is_still_unchanged_by_hash(deps: Deps) -> None:
    run_all(deps, RUN1)
    deps.transport.add(PLAIN, PDF_A, content_type="application/pdf", etag='"a2"')  # type: ignore[attr-defined]
    results = run_all(deps, RUN2)[1]
    assert (results["PUB-FDA-001"]["status"], results["PUB-FDA-001"]["reason"]) == (
        "UNCHANGED",
        "",
    )


def test_page_uses_doc_last_modified(deps: Deps) -> None:
    from tests.unit.ingest.docs import page

    body = page("<ul><li>2025 season</li><li>2026</li></ul>")
    deps.transport.add(  # type: ignore[attr-defined]
        LIST, body, content_type="text/html", last_modified="Wed, 02 Dec 2026 01:00:00 GMT"
    )
    results = _second_run(deps)
    assert (results["PUB-FDA-005"]["status"], results["PUB-FDA-005"]["reason"]) == (
        "UNCHANGED",
        "not_modified",
    )
    sent = _headers_of(deps, LIST)[-1]
    assert sent["If-Modified-Since"] == "Wed, 02 Dec 2026 01:00:00 GMT"
    assert "list_page" in results["PUB-FDA-005"]["check_needed"]


def test_link_step_page_is_unconditional_body_is_conditional(deps: Deps) -> None:
    deps.transport.add(  # type: ignore[attr-defined]
        "https://" + f.HOST + "/files/g.pdf", PDF_A, content_type="application/pdf", etag='"g"'
    )
    results = _second_run(deps)
    assert results["PUB-FDA-002"]["reason"] == "not_modified"
    assert "If-None-Match" not in _headers_of(deps, "https://" + f.HOST + "/page")[-1]
    assert _headers_of(deps, "https://" + f.HOST + "/files/g.pdf")[-1]["If-None-Match"] == '"g"'


def test_no_validators_for_version_of_backfill_api_or_unknown(deps: Deps) -> None:
    run_all(deps, RUN1)
    item = {"source": "FDA", "doc_id": "PUB-FDA-001", "kind": "regulation", "url": PLAIN}
    found = conditional.validators(deps.store, item, "manual")
    assert found is not None
    assert found.for_url(PLAIN) == {"If-None-Match": '"a1"'}
    assert found.for_url(PLAIN + "?moved") is None  # another URL never gets the validator
    assert conditional.validators(deps.store, item, "backfill") is None
    assert conditional.validators(deps.store, {**item, "kind": "version_of"}, "manual") is None
    assert conditional.validators(deps.store, {**item, "api_kind": "law"}, "manual") is None
    assert conditional.validators(deps.store, {**item, "doc_id": "NEVER-SEEN"}, "manual") is None


def test_latest_without_validators_or_version_is_none(deps: Deps) -> None:
    pk = "DOC#FDA#X"
    item = {"source": "FDA", "doc_id": "X", "kind": "regulation", "url": PLAIN}
    deps.store.registry.transact(
        [{"Put": {"Item": {"PK": pk, "SK": "LATEST", "url": PLAIN, "ver_sk": "VER#a#b"}}}]
    )
    assert conditional.validators(deps.store, item, "manual") is None  # no etag / last_modified
    deps.store.registry.transact(
        [
            {
                "Put": {
                    "Item": {
                        "PK": pk,
                        "SK": "LATEST",
                        "url": PLAIN,
                        "ver_sk": "VER#a#b",
                        "etag": "e",
                    }
                }
            }
        ]
    )
    assert conditional.validators(deps.store, item, "manual") is None  # version item missing

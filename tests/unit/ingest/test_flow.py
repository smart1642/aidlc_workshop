"""The four collect handlers end to end on moto + a fake site (06 6.1~6.4, acceptance of P02)."""

from __future__ import annotations

import json
from typing import Any

import pytest

pytest.importorskip("moto")

from ingest.collect.handlers import finalize
from ingest.collect.handlers.deps import Deps
from ingest.collect.store import check_contract
from tests.unit.ingest import fake_cfg as f
from tests.unit.ingest.flow import DAY2, PDF_B, run_all

RUN1 = "collect-2026-12-04"
RUN2 = "collect-2026-12-05"


def _status(results: dict[str, dict[str, Any]]) -> dict[str, tuple[str, str]]:
    return {k: (v["status"], v["reason"]) for k, v in sorted(results.items())}


def test_first_run(deps: Deps) -> None:
    out, results, fin = run_all(deps, RUN1)
    assert out["expected_count"] == 9
    assert _status(results) == {
        "PUB-FDA-001": ("NEW", ""),
        "PUB-FDA-002": ("NEW", ""),
        "PUB-FDA-003": ("NEW", ""),
        "PUB-FDA-004": ("BLOCKED", "manual_required"),
        "PUB-FDA-005": ("NEW", ""),
        "PUB-FDA-006": ("BLOCKED", "manual_required"),
        "PUB-LAW-001": ("BLOCKED", "api_not_configured"),
        "PUB-LAW-002": ("BLOCKED", "api_not_configured"),
    }
    assert "list_page" in results["PUB-FDA-005"]["check_needed"]
    assert results["PUB-FDA-005"]["s3_key"] is None  # raw/ only for versioned kinds
    linked = results["PUB-FDA-002"]
    assert linked["source_url"] == "https://" + f.HOST + "/files/g.pdf"
    assert linked["s3_key"].startswith("raw/FDA/FDA-LINKED/")
    meta = json.loads(deps.store.objects.get(linked["meta_key"]))
    check_contract("raw_meta.schema.json", meta)
    assert meta["page"]["url"] == "https://" + f.HOST + "/page"
    assert results["PUB-FDA-003"]["source_url"] == "https://" + f.FILES + "/direct.pdf"
    # User-Agent carries the contact from context, never from the repo (D-028)
    t = deps.transport
    assert all(h["User-Agent"] == "rqa-collector/0.1.0 (+ops@example.test)" for _, h in t.calls)  # type: ignore[attr-defined]
    # spacing: wait_s from max(min_interval 1.5, Crawl-delay 2) for the link step
    assert deps.clock.sleeps == [2.0]  # type: ignore[attr-defined]
    # finalize: counts, manifest (versioned NEW only), dup row copied, summary
    assert fin["counts"]["new"] == 5  # 001, 002, 003, 005 + the dup copy of 001
    assert fin["counts"]["blocked"] == 4
    assert fin["result_code"] == "OK"
    manifest = deps.store.get_json(fin["manifest_key"])
    check_contract("manifest.schema.json", manifest)
    assert manifest["schema_version"] == "1.1"
    assert sorted(i["doc_id"] for i in manifest["items"]) == [
        "FDA-DIRECT",
        "FDA-LINKED",
        "PUB-FDA-001",
    ]
    summary = deps.store.get_json(fin["summary_key"])
    assert summary["automation"]["auto_targets"] == 6  # http 001/002/003/005 + api 2
    assert summary["automation"]["auto_ok"] == 4
    assert [r["site_code"] for r in summary["manual_rows"]] == ["PUB-FDA-004", "PUB-FDA-006"]
    md = deps.store.objects.get(finalize.summary_key(RUN1, "md")).decode()
    assert "manual_put.py" in md
    assert "PUB-FDA-004" in md
    dup = deps.store.registry.get("DOC#FDA#PUB-FDA-001", "RES#" + RUN1 + "#PUB-FDA-007")
    assert dup is not None
    assert dup["row_status"] == "NEW"
    assert deps.store.registry.get("RUN#" + RUN1, "META")["result_code"] == "OK"
    assert fin["ingest_run_id"] == "ingest-2026-12-04"


def test_second_run_is_all_unchanged_then_a_change_is_seen(deps: Deps) -> None:
    run_all(deps, RUN1)
    deps.clock.moment = DAY2  # type: ignore[attr-defined]
    _, results, fin = run_all(deps, RUN2)
    fetched = {k: v["status"] for k, v in results.items() if v["status"] != "BLOCKED"}
    assert set(fetched.values()) == {"UNCHANGED"}
    assert fin["manifest_key"] == ""
    assert fin["n_items"] == 0
    deps.transport.add("https://" + f.HOST + "/plain.pdf", PDF_B, content_type="application/pdf")  # type: ignore[attr-defined]
    _, results, fin = run_all(deps, "collect-2026-12-06")
    assert results["PUB-FDA-001"]["status"] == "CHANGED"
    assert results["PUB-FDA-001"]["prev_content_hash"]
    assert fin["n_items"] == 1


@pytest.mark.parametrize(
    ("change", "site", "expected"),
    [
        ("link_missing", "PUB-FDA-002", ("NOT_FOUND", "link_not_found")),
        ("no_link_rule", "PUB-FDA-001", ("BLOCKED", "link_rule_missing")),
        ("disallow", "PUB-FDA-001", ("BLOCKED", "robots_disallow")),
        ("robots_5xx", "PUB-FDA-001", ("BLOCKED", "robots_unreachable")),
        ("block_page", "PUB-FDA-001", ("BLOCKED", "block_pattern")),
        ("off_domain", "PUB-FDA-001", ("QUARANTINED", "domain")),
        ("http_404", "PUB-FDA-001", ("NOT_FOUND", "http_404")),
        ("not_pdf", "PUB-FDA-003", ("QUARANTINED", None)),
    ],
)
def test_failure_cases(deps: Deps, change: str, site: str, expected: tuple[str, Any]) -> None:
    t = deps.transport
    host = "https://" + f.HOST
    if change == "link_missing":
        t.add(
            host + "/page",
            b"<html><body>" + b"no link here " * 20 + b"</body></html>",  # type: ignore[attr-defined]
            content_type="text/html",
        )
    elif change == "no_link_rule":
        t.add(
            host + "/plain.pdf",
            b"<html><body>" + b"a landing page " * 20 + b"</body></html>",  # type: ignore[attr-defined]
            content_type="text/html",
        )
    elif change == "disallow":
        t.add(host + "/robots.txt", b"User-agent: rqa-collector\nDisallow: /plain\n")  # type: ignore[attr-defined]
    elif change == "robots_5xx":
        t.add(host + "/robots.txt", status=503)  # type: ignore[attr-defined]
    elif change == "block_page":
        t.add(
            host + "/plain.pdf",
            b"<html>Access Denied</html>" + b" " * 200,
            content_type="text/html",
        )  # type: ignore[attr-defined]
    elif change == "off_domain":
        t.add(host + "/plain.pdf", status=302, location="https://elsewhere.example.test/x.pdf")  # type: ignore[attr-defined]
    elif change == "http_404":
        t.add(host + "/plain.pdf", status=404)  # type: ignore[attr-defined]
    elif change == "not_pdf":
        t.add("https://" + f.FILES + "/direct.pdf", b"PK\x03\x04 not a pdf" + b"x" * 300)  # type: ignore[attr-defined]
    _, results, fin = run_all(deps, RUN1)
    status, reason = results[site]["status"], results[site]["reason"]
    assert status == expected[0]
    if expected[1] is not None:
        assert reason == expected[1]
    if status == "QUARANTINED":
        keys = list(deps.store.objects.list("raw/_quarantine/" + RUN1 + "/FDA/"))
        assert any(k.endswith(".reason.json") for k in keys)
    if change == "block_page":
        assert "crawl_suspect" in results[site]["check_needed"]
    if change in ("disallow", "robots_5xx"):
        assert host + "/plain.pdf" not in t.urls()  # type: ignore[attr-defined]
    assert fin["result_code"] == "OK"

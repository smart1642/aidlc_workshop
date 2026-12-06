"""Q02 rules end to end on moto + the fake site (06-collect-dates.md 14.2, CL-12).

One test (or a small group) per rule: shrink, revert, same_label_policy (both values), host
streak, robots_override, hub matching and attachments, size drop, and the rerun of the same
fixtures with zero fake new versions. Hosts are under .example.test; no real site is called.
"""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime
from typing import Any

import pytest

pytest.importorskip("moto")

from ingest.collect.config import validate
from ingest.collect.handlers import finalize
from ingest.collect.handlers.deps import Deps
from ingest.collect.http import TransportError
from ingest.collect.pipeline import hub_key
from ingest.collect.store import check_contract, doc_pk
from rqa_common import s3keys
from tests.unit.ingest import fake_cfg as f
from tests.unit.ingest.docs import make_pdf, page
from tests.unit.ingest.flow import DAY2, run_all

RUN1, RUN2, RUN3, RUN4 = (
    "collect-2026-12-04",
    "collect-2026-12-04-2",
    "collect-2026-12-04-3",
    "collect-2026-12-04-4",
)
DAY3 = datetime(2026, 12, 6, 1, tzinfo=UTC)
DAY4 = datetime(2026, 12, 7, 1, tzinfo=UTC)
PLAIN = "https://" + f.HOST + "/plain.pdf"
PDF = "application/pdf"


def big_pdf(tag: str, *, stamp: str = "") -> bytes:
    """About 3,000 characters of text: over collect.shrink_prev_min_chars."""
    lines = [
        str(i) + ". Section " + tag + " of the fake guideline on invented products, records."
        for i in range(40)
    ]
    pages = [lines[:20], lines[20:]]
    if stamp:
        pages[1] = [*pages[1], "Printed on " + stamp]
    return make_pdf(pages)


BIG_A, BIG_B = big_pdf("alpha"), big_pdf("beta")
SMALL = make_pdf([["Short notice page. " * 14]])  # about 250 characters: under 20% of 3,000


def _rows(*sites: str) -> list[dict[str, str]]:
    return [r for r in f.ROWS if r["site_code"] in sites]


def _cfg(*, docs: list[dict[str, Any]] | None = None, **source: Any) -> Any:
    data = copy.deepcopy(f.BASE)
    data["sources"][0].update(source)
    data["docs"] += docs or []
    return validate(data)


def _vers(deps: Deps, doc_id: str) -> list[dict[str, Any]]:
    return deps.store.registry.query(doc_pk("FDA", doc_id), "VER#")


def _latest(deps: Deps, doc_id: str) -> dict[str, Any]:
    item = deps.store.registry.get(doc_pk("FDA", doc_id), "LATEST")
    assert item is not None
    return item


def _new_or_changed(results: dict[str, dict[str, Any]]) -> list[str]:
    return sorted(k for k, v in results.items() if v["status"] in ("NEW", "CHANGED"))


def _serve(deps: Deps, url: str, body: bytes, ctype: str = PDF) -> None:
    deps.transport.add(url, body, content_type=ctype)  # type: ignore[attr-defined]


def _day(deps: Deps, moment: datetime) -> None:
    deps.clock.moment = moment  # type: ignore[attr-defined]


# --- 1. shrink ---------------------------------------------------------------------------------


def test_shrink_blocks_a_much_shorter_body_without_a_version(deps: Deps) -> None:
    _serve(deps, PLAIN, BIG_A)
    _, r1, _ = run_all(deps, RUN1, _rows("PUB-FDA-001"))
    assert r1["PUB-FDA-001"]["status"] == "NEW"
    latest = _latest(deps, "PUB-FDA-001")
    assert latest["text_chars"] > 2000
    assert (latest["fmt"], latest["bytes"]) == ("pdf", len(BIG_A))
    _serve(deps, PLAIN, SMALL)
    _day(deps, DAY2)
    _, r2, fin = run_all(deps, RUN2, _rows("PUB-FDA-001"))
    row = r2["PUB-FDA-001"]
    assert (row["status"], row["reason"]) == ("BLOCKED", "shrink")
    assert row["check_needed"] == "crawl_suspect"
    assert row["s3_key"] is None
    assert len(_vers(deps, "PUB-FDA-001")) == 1
    assert _latest(deps, "PUB-FDA-001")["ver_sk"] == latest["ver_sk"]
    raw = list(deps.store.objects.list("raw/FDA/PUB-FDA-001/"))
    assert all(".meta.json" in k or k.endswith(latest["file_sha"] + ".pdf") for k in raw)
    assert fin["n_items"] == 0


def test_shrink_does_not_apply_to_a_short_previous_body(deps: Deps) -> None:
    run_all(deps, RUN1, _rows("PUB-FDA-001"))  # PDF_A: 248 characters
    _serve(deps, PLAIN, make_pdf([["Tiny. " * 40]]))
    _day(deps, DAY2)
    _, r2, _ = run_all(deps, RUN2, _rows("PUB-FDA-001"))
    assert r2["PUB-FDA-001"]["status"] == "CHANGED"


# --- 2. revert ---------------------------------------------------------------------------------


def test_a_past_hash_reverts_latest_without_a_new_version(deps: Deps) -> None:
    _serve(deps, PLAIN, BIG_A)
    run_all(deps, RUN1, _rows("PUB-FDA-001"))
    first = _latest(deps, "PUB-FDA-001")
    _serve(deps, PLAIN, BIG_B)
    _day(deps, DAY2)
    _, r2, _ = run_all(deps, RUN2, _rows("PUB-FDA-001"))
    assert r2["PUB-FDA-001"]["status"] == "CHANGED"
    second = _latest(deps, "PUB-FDA-001")
    assert second["ver_sk"] != first["ver_sk"]
    _serve(deps, PLAIN, BIG_A)
    _day(deps, DAY3)
    _, r3, fin = run_all(deps, RUN3, _rows("PUB-FDA-001"))
    row = r3["PUB-FDA-001"]
    assert (row["status"], row["reason"]) == ("UNCHANGED", "reverted")
    back = _latest(deps, "PUB-FDA-001")
    assert back["ver_sk"] == first["ver_sk"]
    assert (back["version_id"], back["content_hash"]) == (
        first["version_id"],
        first["content_hash"],
    )
    assert len(_vers(deps, "PUB-FDA-001")) == 2
    assert fin["n_items"] == 0
    res = deps.store.registry.get(doc_pk("FDA", "PUB-FDA-001"), "RES#" + RUN3 + "#PUB-FDA-001")
    assert res is not None
    assert res["linked_sk"] == first["ver_sk"]
    _day(deps, DAY4)
    _, r4, _ = run_all(deps, RUN4, _rows("PUB-FDA-001"))
    assert (r4["PUB-FDA-001"]["status"], r4["PUB-FDA-001"]["reason"]) == ("UNCHANGED", "")


# --- 3. same_label_policy ------------------------------------------------------------------------


def _same_day_change(deps: Deps) -> dict[str, Any]:
    """The same collection date (same label) and a different body: a silent correction."""
    _serve(deps, PLAIN, BIG_A)
    run_all(deps, RUN1, _rows("PUB-FDA-001"))
    _serve(deps, PLAIN, BIG_B)
    _, r2, fin = run_all(deps, RUN2, _rows("PUB-FDA-001"))
    return {"row": r2["PUB-FDA-001"], "fin": fin}


def test_same_label_auto_r2_makes_an_r2_version(deps: Deps) -> None:
    out = _same_day_change(deps)
    row = out["row"]
    assert row["status"] == "CHANGED"
    assert row["version_id_provisional"].endswith(".r2")
    assert row["check_needed"] == "same_date_review"
    assert len(_vers(deps, "PUB-FDA-001")) == 2
    assert not deps.store.objects.exists(finalize.review_key(RUN2))


def test_same_label_review_holds_the_body_and_writes_a_review_line(deps: Deps) -> None:
    deps.cfg = _cfg(same_label_policy="review")
    out = _same_day_change(deps)
    row = out["row"]
    assert (row["status"], row["reason"]) == ("UNCHANGED", "same_label_held")
    assert row["check_needed"] == "same_date_review"
    assert row["s3_key"] is None
    assert len(_vers(deps, "PUB-FDA-001")) == 1
    first_latest = _latest(deps, "PUB-FDA-001")
    doc = deps.store.registry.get(doc_pk("FDA", "PUB-FDA-001"), "DOC")
    assert doc is not None
    pending = doc["pending_review"]
    assert pending["run_id"] == RUN2
    assert pending["s3_key"] == s3keys.review_same_label_key(
        RUN2, "FDA", "PUB-FDA-001", pending["file_sha"], ".pdf"
    )
    assert deps.store.objects.get(pending["s3_key"]) == BIG_B
    meta_key = s3keys.review_same_label_meta_key(RUN2, "FDA", "PUB-FDA-001", pending["file_sha"])
    check_contract("raw_meta.schema.json", json.loads(deps.store.objects.get(meta_key)))
    lines = deps.store.objects.get(finalize.review_key(RUN2)).decode().splitlines()
    assert len(lines) == 1
    line = json.loads(lines[0])
    assert (line["kind"], line["doc_id"], line["reason"]) == (
        "same_label_changed",
        "PUB-FDA-001",
        "same_label_held",
    )
    assert line["version_id"] == first_latest["version_id"]
    summary = deps.store.get_json(out["fin"]["summary_key"])
    assert summary["review_items"][0]["kind"] == "same_label_changed"
    md = deps.store.objects.get(finalize.summary_key(RUN2, "md")).decode()
    assert "same_label_changed: PUB-FDA-001" in md
    # the same body again: not stored again, no new review line, still held
    _, r3, _ = run_all(deps, RUN3, _rows("PUB-FDA-001"))
    assert (r3["PUB-FDA-001"]["status"], r3["PUB-FDA-001"]["reason"]) == (
        "UNCHANGED",
        "same_label_held",
    )
    assert "review" not in r3["PUB-FDA-001"]
    assert not deps.store.objects.exists(finalize.review_key(RUN3))
    assert list(deps.store.objects.list("review/same_label/run_id=" + RUN3 + "/")) == []
    assert _latest(deps, "PUB-FDA-001")["ver_sk"] == first_latest["ver_sk"]


def test_same_label_review_on_another_date_is_a_normal_change(deps: Deps) -> None:
    deps.cfg = _cfg(same_label_policy="review")
    _serve(deps, PLAIN, BIG_A)
    run_all(deps, RUN1, _rows("PUB-FDA-001"))
    _serve(deps, PLAIN, BIG_B)
    _day(deps, DAY2)
    _, r2, _ = run_all(deps, RUN2, _rows("PUB-FDA-001"))
    assert r2["PUB-FDA-001"]["status"] == "CHANGED"
    assert "same_date_review" not in r2["PUB-FDA-001"]["check_needed"]


# --- 4. host streak ------------------------------------------------------------------------------

HOST_ROWS = ("PUB-FDA-001", "PUB-FDA-002", "PUB-FDA-005")


def test_two_failures_in_a_row_skip_the_rest_of_the_host(deps: Deps) -> None:
    t = deps.transport
    t.add(PLAIN, status=429)  # type: ignore[attr-defined]
    t.routes["https://" + f.HOST + "/page"] = TransportError("connect_timeout", "x")  # type: ignore[attr-defined]
    _, r1, fin = run_all(deps, RUN1, _rows(*HOST_ROWS))
    assert r1["PUB-FDA-001"]["reason"] == "http_429"
    assert r1["PUB-FDA-002"]["reason"] == "connect_timeout"
    assert (r1["PUB-FDA-005"]["status"], r1["PUB-FDA-005"]["reason"]) == (
        "BLOCKED",
        "host_skipped",
    )
    assert "https://" + f.HOST + "/list" not in t.urls()  # type: ignore[attr-defined]
    state = deps.store.registry.get("HOST#" + f.HOST, "STATE")
    assert state is not None
    assert (state["run_id"], state["streak"], state["last_failure_reason"]) == (
        RUN1,
        2,
        "connect_timeout",
    )
    summary = deps.store.get_json(fin["summary_key"])
    assert summary["host_skipped"] == 1
    # the next run starts again from zero
    _serve(deps, PLAIN, BIG_A)
    _serve(deps, "https://" + f.HOST + "/page", page('<a href="/files/g.pdf">PDF</a>'), "text/html")
    _day(deps, DAY2)
    _, r2, _ = run_all(deps, RUN2, _rows(*HOST_ROWS))
    assert {v["status"] for v in r2.values()} == {"NEW"}
    state = deps.store.registry.get("HOST#" + f.HOST, "STATE")
    assert state is not None
    assert (state["run_id"], state["streak"]) == (RUN2, 0)


def test_403_does_not_count_and_a_success_resets(deps: Deps) -> None:
    deps.transport.add(PLAIN, status=403)  # type: ignore[attr-defined]
    deps.transport.add("https://" + f.HOST + "/page", status=429)  # type: ignore[attr-defined]
    _, r1, _ = run_all(deps, RUN1, _rows(*HOST_ROWS))
    assert r1["PUB-FDA-001"]["reason"] == "http_403"
    assert r1["PUB-FDA-005"]["status"] == "NEW"  # streak 1 only: 403 is not counted
    state = deps.store.registry.get("HOST#" + f.HOST, "STATE")
    assert state is not None
    assert state["streak"] == 0  # the list page answered: reset


def test_api_and_skipped_rows_have_no_host_state(deps: Deps) -> None:
    _, r1, _ = run_all(deps, RUN1, _rows("PUB-FDA-004", "PUB-LAW-001"))
    assert r1["PUB-FDA-004"]["reason"] == "manual_required"
    assert deps.store.registry.query("HOST#" + f.HOST, "STATE") == []
    assert deps.store.registry.query("HOST#" + f.API_HOST, "STATE") == []


# --- 5. robots_override ------------------------------------------------------------------------

PRIVATE = "https://" + f.HOST + "/private/r.pdf"
PRIVATE_DOC = {
    "doc_id": "FDA-PRIVATE",
    "source": "FDA",
    "site_code": "PUB-FDA-008",
    "title": "Behind a Disallow",
    "url": PRIVATE,
}
PRIVATE_ROW = f.row("PUB-FDA-008", "https://" + f.HOST + "/private/r.pdf")


def test_robots_disallow_is_kept_without_an_exception(deps: Deps) -> None:
    deps.cfg = _cfg(docs=[PRIVATE_DOC])
    _serve(deps, PRIVATE, BIG_A)
    _, r1, _ = run_all(deps, RUN1, [PRIVATE_ROW])
    assert (r1["PUB-FDA-008"]["status"], r1["PUB-FDA-008"]["reason"]) == (
        "BLOCKED",
        "robots_disallow",
    )
    assert PRIVATE not in deps.transport.urls()  # type: ignore[attr-defined]


def test_robots_override_with_a_reason_is_followed_and_counted(deps: Deps) -> None:
    doc = {**PRIVATE_DOC, "robots_override": True, "reason": "no other route (test only)"}
    deps.cfg = _cfg(docs=[doc])
    _serve(deps, PRIVATE, BIG_A)
    _, r1, fin = run_all(deps, RUN1, [PRIVATE_ROW])
    row = r1["PUB-FDA-008"]
    assert row["status"] == "NEW"
    assert row["robots_override"] is True
    summary = deps.store.get_json(fin["summary_key"])
    assert summary["robots_override"] == ["PUB-FDA-008"]
    assert (
        "## robots 예외 (H-28)" in deps.store.objects.get(finalize.summary_key(RUN1, "md")).decode()
    )


def test_robots_override_needs_a_reason() -> None:
    from rqa_common.errors import ConfigError

    with pytest.raises(ConfigError, match="schema") as e:
        _cfg(docs=[{**PRIVATE_DOC, "robots_override": True}])
    assert "reason" in str(e.value.hint)


# --- 6. hub matching and attachments ----------------------------------------------------------

HUB_URL = "https://" + f.HOST + "/hub"
HUB_PAGE = page(
    '<a href="/g/q2r2.pdf">Q2(R2) Validation</a>'
    '<a href="/g/q9-a.pdf">Q9(R1) Part A</a><a href="/g/q9-b.pdf">Q9(R1) Part B</a>'
    '<a href="/g/q2r2a.pdf">Q2(R2)A annex</a>'
)
HUB_CFG = {"code_pattern": r"(?P<code>Q\d+\(R\d+\))"}


def _hub_rows() -> list[dict[str, str]]:
    return [
        f.row("PUB-FDA-010", HUB_URL, fetch="hub_match", title="ICH Q2(R2) guideline"),
        f.row("PUB-FDA-011", HUB_URL, fetch="hub_match", title="ICH Q9(R1) risk"),
        f.row("PUB-FDA-012", HUB_URL, fetch="hub_match", title="ICH Q99 unknown"),
    ]


def test_hub_match_takes_the_one_link_and_refuses_zero_or_two(deps: Deps) -> None:
    deps.cfg = _cfg(hub=HUB_CFG)
    _serve(deps, HUB_URL, HUB_PAGE, "text/html")
    _serve(deps, "https://" + f.HOST + "/g/q2r2.pdf", BIG_A)
    _, r1, fin = run_all(deps, RUN1, _hub_rows())
    assert r1["PUB-FDA-010"]["status"] == "NEW"
    assert r1["PUB-FDA-010"]["source_url"] == "https://" + f.HOST + "/g/q2r2.pdf"
    assert r1["PUB-FDA-010"]["hub_auto"] is True
    for site, n in (("PUB-FDA-011", 2), ("PUB-FDA-012", 0)):
        row = r1[site]
        assert (row["status"], row["reason"]) == ("BLOCKED", "hub_mapping_missing")
        assert row["review"][0]["kind"] == "hub_mapping_missing"
        assert len(row["review"][0]["payload"]["candidates"]) == n
    # the hub page is read once per run and kept in staging only
    assert deps.transport.urls().count(HUB_URL) == 1  # type: ignore[attr-defined]
    assert deps.store.objects.exists(hub_key(RUN1, HUB_URL))
    assert not any("hub" in k for k in deps.store.objects.list("raw/"))
    summary = deps.store.get_json(fin["summary_key"])
    assert summary["hub"] == {"rows": 3, "auto": 3, "ok": 1, "mapping_missing": 2}
    assert summary["automation"]["auto_targets"] == 3
    lines = deps.store.objects.get(finalize.review_key(RUN1)).decode().splitlines()
    assert sorted(json.loads(x)["doc_id"] for x in lines) == ["PUB-FDA-011", "PUB-FDA-012"]


def test_hub_rows_stay_manual_without_hub_rules(deps: Deps) -> None:
    _, r1, fin = run_all(deps, RUN1, _hub_rows())
    assert {v["reason"] for v in r1.values()} == {"manual_required"}
    assert deps.store.get_json(fin["summary_key"])["hub"]["auto"] == 0


SEARCH_URL = "https://" + f.HOST + "/search?q=fake"
POST_URL = "https://" + f.HOST + "/board/view?id=7"
ATT_URL = "https://" + f.HOST + "/down.do?fileId=F1"
SEARCH_ROW = f.row("PUB-FDA-013", SEARCH_URL, fetch="hub_search", title="가짜 고시 개정")


def _search_site(deps: Deps) -> None:
    deps.cfg = _cfg(
        hub={"file_id_pattern": r"fileId=(?P<id>F\d+)"},
        match={"attach_pattern": r"\.pdf$"},
    )
    _serve(
        deps,
        SEARCH_URL,
        page('<a href="/board/view?id=7">가짜 고시 개정</a><a href="/board/view?id=6">다른 글</a>'),
        "text/html",
    )
    _serve(
        deps,
        POST_URL,
        page(
            '<a href="/down.do?fileId=F0">이전 이력.hwp</a>'
            '<a href="/down.do?fileId=F1">가짜고시.pdf</a>'
        ),
        "text/html",
    )
    _serve(deps, ATT_URL, BIG_A)


def test_hub_search_goes_post_then_attachment_and_skips_a_known_one(deps: Deps) -> None:
    _search_site(deps)
    _, r1, _ = run_all(deps, RUN1, [SEARCH_ROW])
    row = r1["PUB-FDA-013"]
    assert row["status"] == "NEW"
    assert row["source_url"] == ATT_URL
    att = deps.store.registry.get(doc_pk("FDA", "PUB-FDA-013"), "ATT#F1")
    assert att is not None
    assert att["ver_sk"] == _latest(deps, "PUB-FDA-013")["ver_sk"]
    _day(deps, DAY2)
    deps.transport.calls.clear()  # type: ignore[attr-defined]
    _, r2, fin = run_all(deps, RUN2, [SEARCH_ROW])
    row = r2["PUB-FDA-013"]
    assert (row["status"], row["reason"]) == ("UNCHANGED", "known_attachment")
    assert ATT_URL not in deps.transport.urls()  # type: ignore[attr-defined]
    res = deps.store.registry.get(doc_pk("FDA", "PUB-FDA-013"), "RES#" + RUN2 + "#PUB-FDA-013")
    assert res is not None
    assert res["linked_sk"] == att["ver_sk"]
    assert fin["n_items"] == 0


def test_hub_search_without_an_attach_pattern_is_blocked(deps: Deps) -> None:
    _search_site(deps)
    deps.cfg = _cfg(hub={"file_id_pattern": r"fileId=(?P<id>F\d+)"})
    _, r1, _ = run_all(deps, RUN1, [SEARCH_ROW])
    assert (r1["PUB-FDA-013"]["status"], r1["PUB-FDA-013"]["reason"]) == (
        "BLOCKED",
        "link_rule_missing",
    )


def test_hub_link_off_domain_is_quarantined(deps: Deps) -> None:
    deps.cfg = _cfg(hub=HUB_CFG)
    _serve(
        deps,
        HUB_URL,
        page('<a href="https://elsewhere.example.test/q2r2.pdf">Q2(R2)</a>'),
        "text/html",
    )
    _, r1, _ = run_all(deps, RUN1, _hub_rows()[:1])
    assert (r1["PUB-FDA-010"]["status"], r1["PUB-FDA-010"]["reason"]) == ("QUARANTINED", "domain")


# --- 7. size drop warning ---------------------------------------------------------------------


def test_size_drop_is_a_warning_only(deps: Deps) -> None:
    deps.cfg = _cfg(size={"pdf": [200, 1000000], "drop_ratio": 0.9})
    _serve(deps, PLAIN, BIG_A)
    run_all(deps, RUN1, _rows("PUB-FDA-001"))
    # a different body of about 1,500 characters: half the bytes, not under the shrink rule
    _serve(deps, PLAIN, make_pdf([["Rewritten fake guideline " + str(i) for i in range(60)]]))
    _day(deps, DAY2)
    _, r2, fin = run_all(deps, RUN2, _rows("PUB-FDA-001"))
    assert r2["PUB-FDA-001"]["status"] == "CHANGED"
    assert r2["PUB-FDA-001"]["warnings"] == ["size_drop"]
    summary = deps.store.get_json(fin["summary_key"])
    assert summary["size_drop"] == ["PUB-FDA-001"]
    assert any("size.drop_ratio" in w for w in summary["warnings"])


# --- rerun: zero fake new versions ----------------------------------------------------------------


def test_rerun_of_the_same_fixtures_makes_no_new_version(deps: Deps) -> None:
    """Acceptance (14.2): the same fixtures twice -> 0 NEW / CHANGED on the rerun, also with a
    re-stamped body, a block page, a shrunk page, a hub row and a held same-label body."""
    deps.cfg = _cfg(
        hash={"mode": "text", "strip_patterns": [r"Printed on .*$"]},
        hub=HUB_CFG,
        same_label_policy="review",
    )
    rows = [*_rows("PUB-FDA-001", "PUB-FDA-002", "PUB-FDA-003", "PUB-FDA-005"), _hub_rows()[0]]
    _serve(deps, PLAIN, big_pdf("alpha", stamp="2026-12-04 10:00"))
    _serve(deps, "https://" + f.HOST + "/files/g.pdf", BIG_B)
    _serve(deps, "https://" + f.FILES + "/direct.pdf", big_pdf("delta"))
    _serve(deps, HUB_URL, HUB_PAGE, "text/html")
    _serve(deps, "https://" + f.HOST + "/g/q2r2.pdf", big_pdf("hub"))
    _, r1, _ = run_all(deps, RUN1, rows)
    assert len(_new_or_changed(r1)) == 5
    n_ver = sum(
        len(_vers(deps, d)) for d in ("PUB-FDA-001", "FDA-LINKED", "FDA-DIRECT", "PUB-FDA-010")
    )
    # rerun, same day: identical fixtures
    _, r2, fin2 = run_all(deps, RUN2, rows)
    assert _new_or_changed(r2) == []
    assert fin2["n_items"] == 0
    # rerun with noise: new stamp (other file_sha, same text), a block page, a shrunk page
    _serve(deps, PLAIN, big_pdf("alpha", stamp="2026-12-04 11:30"))
    deps.transport.add(  # type: ignore[attr-defined]
        "https://" + f.HOST + "/files/g.pdf",
        b"<html>Access Denied</html>" + b" " * 200,
        content_type="text/html",
    )
    _serve(deps, "https://" + f.FILES + "/direct.pdf", SMALL)
    _, r3, fin3 = run_all(deps, RUN3, rows)
    assert _new_or_changed(r3) == []
    assert (
        r3["PUB-FDA-001"]["status"],
        r3["PUB-FDA-002"]["reason"],
        r3["PUB-FDA-003"]["reason"],
    ) == (
        "UNCHANGED",
        "block_pattern",
        "shrink",
    )
    assert fin3["n_items"] == 0
    n_after = sum(
        len(_vers(deps, d)) for d in ("PUB-FDA-001", "FDA-LINKED", "FDA-DIRECT", "PUB-FDA-010")
    )
    assert n_after == n_ver

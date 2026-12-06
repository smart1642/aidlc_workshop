"""ingest/collect/targets.py: document items of 06 6.1 and the first-run union (4.4, D-031)."""

from __future__ import annotations

import copy

import pytest

from ingest.collect import targets as tg
from ingest.collect.config import load_sources, validate
from rqa_common.errors import ConfigError
from tests.unit.helpers import REPO_ROOT
from tests.unit.ingest import fake_cfg as f


def _read(name: str) -> list[dict[str, str]]:
    return tg.read_rows((REPO_ROOT / name).read_bytes())


def test_first_run_plan_is_64_rows_34_auto(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(REPO_ROOT))
    rows = tg.union_rows(
        _read("config/targets_public.csv"),
        _read("config/s1_sample.csv"),
        _read("config/golden_docs.csv"),
    )
    t = tg.build_targets(load_sources(), rows)
    counts = tg.plan_counts(t)
    assert (counts["rows"], counts["auto"], counts["manual"]) == (64, 34, 30)
    assert counts["kind"] == {
        "regulation": 60,
        "list_page": 2,
        "version_of": 1,
        "not_a_regulation": 1,
    }
    assert counts["fetch_route"]["http"] == 26
    old = next(i for i in t.items if i["site_code"] == "PUB-LAW-029")
    assert (old["doc_id"], old["kind"], old["api_kind"]) == ("LAW-PHARM-ACT", "version_of", "law")
    assert tg.read_rows(tg.rows_csv(rows)) == rows  # the run input CSV round-trips


def test_items_follow_the_routes() -> None:
    t = tg.build_targets(f.cfg(), f.ROWS)
    by = {i["site_code"]: i for i in t.items}
    assert by["PUB-FDA-001"]["fetch_route"] == "http"
    assert by["PUB-FDA-001"]["skip"] is None
    assert by["PUB-FDA-002"]["link_pattern"] == "/files/.*\\.pdf$"
    direct = by["PUB-FDA-003"]  # hub_match row with a direct URL -> http (D-029)
    assert (direct["fetch_route"], direct["skip"], direct["direct_url"]) == ("http", None, True)
    assert direct["url"] == "https://" + f.FILES + "/direct.pdf"
    assert direct["input_url"].endswith("/hub")
    assert by["PUB-FDA-004"]["skip"] == "manual_required"  # fetch.browser
    assert by["PUB-FDA-004"]["fetch_route"] == "browser"
    assert by["PUB-FDA-005"]["kind"] == "list_page"  # kind kept as given
    assert by["PUB-FDA-006"]["skip"] == "manual_required"  # hub_search without a direct URL
    assert by["PUB-LAW-002"]["doc_id"] == "LAW-A"  # version_of joins the parent document
    assert by["PUB-LAW-001"]["lang"] == "ko"
    assert by["PUB-FDA-001"]["lang"] == "en"
    assert t.dups == [{"site_code": "PUB-FDA-007", "dup_of": "PUB-FDA-001"}]
    assert t.expected_count == 9
    assert t.sources() == [{"source": "FDA", "n": 6}, {"source": "LAW", "n": 2}]


def test_version_of_without_a_doc_row_fails() -> None:
    bad = [f.row("PUB-FDA-009", "https://" + f.HOST + "/x", kind="version_of")]
    with pytest.raises(ConfigError, match="version_of needs a document row"):
        tg.build_targets(f.cfg(), bad)


def test_unknown_source_and_columns_fail() -> None:
    with pytest.raises(ConfigError):
        tg.build_targets(f.cfg(), [{**f.ROWS[0], "source": "NOPE"}])
    with pytest.raises(ConfigError, match="misses columns"):
        tg.read_rows(b"site_code,url\nA,B\n")
    with pytest.raises(ConfigError, match="not in the input list"):
        tg.union_rows(f.ROWS, [{"site_code": "PUB-FDA-999"}])


def test_browser_rows_become_automatic_with_the_browser_lambda(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Q03 (14.3): with feature playwright the browser rows lose `manual_required`."""
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(REPO_ROOT))
    rows = tg.union_rows(
        _read("config/targets_public.csv"),
        _read("config/s1_sample.csv"),
        _read("config/golden_docs.csv"),
    )
    off = tg.plan_counts(tg.build_targets(load_sources(), rows))
    on = tg.plan_counts(tg.build_targets(load_sources(), rows, browser=True))
    n_browser = off["fetch_route"]["browser"]
    assert n_browser == 4
    assert (on["auto"], on["manual"]) == (off["auto"] + n_browser, off["manual"] - n_browser)


def test_browser_item_carries_fetch_fields_and_retry_flag() -> None:
    data = copy.deepcopy(f.BASE)
    doc = next(d for d in data["docs"] if d["doc_id"] == "FDA-BROWSER")
    doc["fetch"] = {"browser": True, "wait_for": "table.docs", "main_link": "Download"}
    doc["match"] = {"link_pattern": "\\.pdf$"}
    cfg = validate(data)
    rows = [*f.ROWS, f.row("PUB-FDA-008", "https://" + f.HOST + "/app", fetch="browser")]
    by = {i["site_code"]: i for i in tg.build_targets(cfg, rows, browser=True).items}
    item = by["PUB-FDA-004"]
    assert (item["fetch_route"], item["skip"], item["fetch_browser"]) == ("browser", None, True)
    assert (item["fetch_wait_for"], item["fetch_main_link"]) == ("table.docs", "Download")
    assert item["fetch_version"] is None
    assert item["link_pattern"] == "\\.pdf$"
    assert item["browser_retry"] is False  # already the browser route
    plain = by["PUB-FDA-008"]  # input row `browser`, no document row
    assert (plain["fetch_route"], plain["skip"], plain["fetch_browser"]) == ("browser", None, False)
    assert by["PUB-FDA-001"]["browser_retry"] is True  # http: short HTML goes to the browser
    assert by["PUB-FDA-003"]["browser_retry"] is True  # direct URL beats the hub route
    assert by["PUB-FDA-006"]["browser_retry"] is False  # skipped (hub_search without rules)
    assert by["PUB-LAW-001"]["browser_retry"] is False  # API route
    off = {i["site_code"]: i for i in tg.build_targets(cfg, rows).items}
    assert off["PUB-FDA-008"]["skip"] == "manual_required"
    assert off["PUB-FDA-001"]["browser_retry"] is False


def test_browser_input_row_with_a_direct_url_stays_http() -> None:
    data = copy.deepcopy(f.BASE)
    data["docs"].append(
        {
            "doc_id": "FDA-APP",
            "source": "FDA",
            "site_code": "PUB-FDA-008",
            "url": "https://" + f.FILES + "/app.pdf",
        }
    )
    rows = [f.row("PUB-FDA-008", "https://" + f.HOST + "/app", fetch="browser")]
    (item,) = tg.build_targets(validate(data), rows, browser=True).items
    assert (item["fetch_route"], item["skip"]) == ("http", None)  # D-029

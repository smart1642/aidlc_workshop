"""Handler edges: run input checks, API rows, missing results, failed sources (06 6.1~6.4)."""

from __future__ import annotations

from typing import Any

import pytest

pytest.importorskip("moto")

from ingest.collect.handlers import discover, download, finalize
from ingest.collect.handlers import targets as targets_handler
from ingest.collect.handlers.deps import Deps, as_list, iso
from ingest.collect.http import Response, TransportError
from rqa_common.errors import ConfigError, ForbiddenError, InvalidError
from tests.unit.ingest import fake_cfg as f
from tests.unit.ingest.flow import DAY1, put_input

RUN = "collect-2026-12-04"
LAW_XML = (
    "<r><law><법령ID>001</법령ID><법령명한글>가짜법</법령명한글><시행일자>20250101</시행일자>"
    "<공포일자>20241220</공포일자><공포번호>9</공포번호></law>"
    "<law><법령ID>001</법령ID><법령명한글>가짜법</법령명한글><시행일자>20240201</시행일자>"
    "<공포일자>20240101</공포일자><공포번호>7</공포번호></law></r>"
)
LAW_BODY = (
    '<?xml version="1.0" encoding="UTF-8"?><법령><조문>'
    + "제1조(목적) 이 법은 가짜 시험용 법이다. " * 10
    + "</조문></법령>"
).encode()


class LawSite:
    """The fake API answers by path; everything else goes to the fake site."""

    def __init__(self, site: Any) -> None:
        self.site = site

    def request(self, url: str, **kw: Any) -> Response:
        if url.startswith("https://" + f.API_HOST + "/DRF/lawSearch.do"):
            return Response(200, url, {}, LAW_XML.encode())
        if url.startswith("https://" + f.API_HOST + "/DRF/lawService.do"):
            return Response(200, url, {}, LAW_BODY)
        return self.site.request(url, **kw)


def _targets(deps: Deps, **event: Any) -> dict[str, Any]:
    return targets_handler.run({"run_id": RUN, "trigger": "manual", **event}, deps)


def test_run_input_checks(deps: Deps) -> None:
    with pytest.raises(InvalidError):
        _targets(deps, input_csv="raw/elsewhere.csv")
    with pytest.raises(InvalidError):
        _targets(deps)
    with pytest.raises(ForbiddenError):
        _targets(deps, input_csv=put_input(deps, RUN), target_account="123456789012")
    with pytest.raises(ConfigError):
        _targets(deps, doc_ids=["NO-SUCH-DOC"])
    out = _targets(
        deps, input_csv=put_input(deps, RUN), target_account="111111111111", start_ingest=False
    )
    assert out["start_ingest"] is False
    assert out["sources"][0] == {
        "source": "FDA",
        "n": 6,
        "run_id": RUN,
        "targets_key": out["targets_key"],
    }


def test_doc_ids_pick_rows_from_the_bundled_list(
    deps: Deps, monkeypatch: pytest.MonkeyPatch, repo_root: Any
) -> None:
    from ingest.collect.config import load_sources

    deps.cfg = load_sources()
    out = _targets(deps, doc_ids=["LAW-PHARM-ACT", "LAW-PHARM-ACT-20592"])
    assert out["expected_count"] == 2
    data = deps.store.get_json(out["targets_key"])
    assert {i["doc_id"] for i in data["items"]} == {"LAW-PHARM-ACT"}


def test_api_rows_resolve_and_download(deps: Deps) -> None:
    deps.cfg = f.with_api("https://" + f.API_HOST + "/DRF")
    deps.transport = LawSite(deps.transport)
    out = _targets(deps, input_csv=put_input(deps, RUN))
    law = next(s for s in out["sources"] if s["source"] == "LAW")
    items = discover.run(law, deps)["items"]
    assert [i["api_id"] for i in items] == ["001", "001"]
    assert items[1]["api_fields"]["published_at"] == "2024-01-01"  # the (7,20240101) version
    results = [download.run(i, deps) for i in items]
    # the fake API returns one body for every id, so the past version is the same content
    # (TODO(H-29): a past version's body request is confirmed on a real response)
    assert [(r["status"], r["reason"]) for r in results] == [("NEW", ""), ("UNCHANGED", "")]
    assert results[0]["mime"] == "application/xml"


def test_api_transport_failure_is_left_to_download(deps: Deps) -> None:
    deps.cfg = f.with_api("https://" + f.API_HOST + "/DRF")

    class Down:
        def request(self, url: str, **kw: Any) -> Response:
            raise TransportError("read_timeout")

    deps.transport = Down()
    out = _targets(deps, input_csv=put_input(deps, RUN))
    law = next(s for s in out["sources"] if s["source"] == "LAW")
    items = discover.run(law, deps)["items"]
    assert all(not i.get("skip") and not i.get("api_id") for i in items)
    assert download.run(items[0], deps)["status"] == "ERROR"


def test_finalize_fills_missing_rows_and_failed_sources(deps: Deps) -> None:
    out = _targets(deps, input_csv=put_input(deps, RUN))
    fda = discover.run(out["sources"][0], deps)
    first = download.run(fda["items"][0], deps)
    fin = finalize.run(
        {
            "targets_key": out["targets_key"],
            "discovered": [
                {
                    "source": "FDA",
                    "status": "OK",
                    "results": [
                        first,
                        {
                            "source": "FDA",
                            "doc_id": "FDA-LINKED",
                            "site_code": "PUB-FDA-002",
                            "status": "ERROR",
                            "reason": "lambda_error",
                        },
                    ],
                },
                {"source": "LAW", "status": "FAILED", "error": {"Error": "Lambda.Unknown"}},
            ],
        },
        deps,
    )
    c = fin["counts"]
    assert c["partial"] is True
    assert c["not_found"] == 4  # FDA 003~006 without a result -> missing_result
    assert c["error"] == 3  # LAW rows -> discover_failed, 002 -> lambda_error
    assert c["new"] == 2  # 001 + its dup copy
    assert fin["result_code"] == "COLLECT_FAILED"  # 1 of 2 sources failed (ratio 0.5)
    assert deps.store.registry.get("RUN", "LATEST") is None
    summary = deps.store.get_json(fin["summary_key"])
    assert summary["reasons"]["discover_failed"] == 2
    assert summary["reasons"]["missing_result"] == 4
    assert summary["reasons"]["lambda_error"] == 1
    res = deps.store.registry.get("DOC#FDA#FDA-LINKED", "RES#" + RUN + "#PUB-FDA-002")
    assert res is not None
    assert res["reason"] == "lambda_error"
    assert any("LAW" in w for w in summary["warnings"])


def test_missing_contact_is_warned(deps: Deps) -> None:
    deps.contact = None
    assert deps.user_agent() == ("rqa-collector/0.1.0", True)
    out = _targets(deps, input_csv=put_input(deps, RUN), doc_ids=None)
    fin = finalize.run({"targets_key": out["targets_key"], "discovered": []}, deps)
    summary = deps.store.get_json(fin["summary_key"])
    assert any("collector_contact" in w for w in summary["warnings"])
    assert fin["manifest_key"] == ""


def test_small_helpers() -> None:
    assert as_list(None) == []
    assert as_list(({"a": 1},)) == [{"a": 1}]
    assert iso(DAY1) == "2026-12-04T01:00:00Z"
    md = finalize.summary_md(
        {
            "run_id": RUN,
            "result_code": "OK",
            "automation": {"auto_targets": 0, "auto_ok": 0, "rate": None},
            "strata_in_raw": [],
            "strata": {},
            "reasons": {},
            "manual_put": "x",
            "manual_rows": [],
            "input_mismatch": [{"site_code": "S", "reason": "link_not_found"}],
            "warnings": ["w"],
        }
    )
    assert "S: link_not_found" in md
    assert md.endswith("- w\n")

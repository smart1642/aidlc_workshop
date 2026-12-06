"""check_gold with `--source fixture` and the source adapters on fakes (12-eval.md 2, 15 4.8)."""

from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

from agent import verify
from agent.sanitize import norm
from eval import check_gold as CG
from eval import golden as G
from eval import sources as S
from rqa_common.adapters.fake import FakeObjectStore, FakeSql
from rqa_common.errors import ConfigError, ForbiddenError, InvalidError
from tests.unit.helpers import REPO_ROOT

FIX = REPO_ROOT / "tests" / "unit" / "fixtures"
SAMPLE = FIX / "qa_sample.jsonl"
SOURCE = FIX / "eval_source"
KEY = "MFDS/MFDS-GMP-REG/제12조의2"


@pytest.fixture(autouse=True)
def out_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    out = tmp_path / "out"
    monkeypatch.setenv("RQA_EVAL_OUT", str(out))
    return out


def _sample() -> list[dict[str, Any]]:
    return G.load_qa(SAMPLE, REPO_ROOT).rows


def _by_qid(qid: str) -> dict[str, Any]:
    return next(i for i in _sample() if i["qid"] == qid)


def test_sample_lists_passed_failed_skipped_stale(out_dir: Path) -> None:
    lines: list[str] = []

    class Out:
        def write(self, s: str) -> None:
            lines.append(s)

    code, result = CG.run(
        str(SAMPLE), source=S.FixtureSource(SOURCE), run_id="eval-qa-x", root=REPO_ROOT, out=Out()
    )
    assert code == 0
    assert result["passed"] == ["G01", "G02", "G03", "G04", "G05", "G06", "G07", "G11"]
    assert result["failed"] == [{"qid": "G08", "reason": "quote_not_found"}]
    assert result["skipped"] == ["G09"]
    assert result["stale"] == ["G07"]
    assert result["doc_not_collected"] == ["G10"]
    assert result["golden_sha"] == G.load_qa(SAMPLE, REPO_ROOT).sha
    saved = json.loads((out_dir / "check_gold_eval-qa-x.json").read_text("utf-8"))
    assert saved == result
    assert any("failed (1): G08:quote_not_found" in s for s in lines)
    assert CG.passed_qids(result) == set(result["passed"])


def test_every_failure_reason_and_fail_rate() -> None:
    good = _by_qid("G01")
    items = [
        good,
        {**good, "qid": "G20", "type": "opinion"},
        {**_by_qid("G05"), "qid": "G21"},
        {**_by_qid("G05"), "qid": "G21"},
        {**good, "qid": "G22", "gold": [{**good["gold"][0], "clause_key": KEY + "의9"}]},
        {**good, "qid": "G23", "gold": [{**good["gold"][0], "quote": "30일 이내"}]},
    ]
    report = CG.check_qa(items, S.FixtureSource(SOURCE), "sha")
    reasons = {f["qid"]: f["reason"] for f in report.failed}
    assert reasons == {
        "G20": "format",
        "G21": "dup_qid",
        "G22": "clause_not_found",
        "G23": "quote_not_found",
    }
    assert report.details["G20"]
    assert report.passed == ["G01"]
    assert report.fail_rate == pytest.approx(5 / 6)


def test_as_of_version_doc_meta_and_doc_not_collected() -> None:
    src = S.FixtureSource(SOURCE)
    as_of_item = _by_qid("G03")
    assert CG.check_qa([as_of_item], src, "s").passed == ["G03"]
    # the same quote with an as_of of the new version is not found (no stale with an as_of)
    moved = {**as_of_item, "as_of": "2025-01-01"}
    assert CG.check_qa([moved], src, "s").failed == [{"qid": "G03", "reason": "quote_not_found"}]
    meta = _by_qid("G06")
    bad_meta = {**meta, "gold": [{**meta["gold"][0], "quote": "2030. 1. 1."}]}
    assert CG.check_qa([meta, {**bad_meta, "qid": "G30"}], src, "s").failed == [
        {"qid": "G30", "reason": "quote_not_found"}
    ]
    missing_doc = {**meta, "qid": "G31", "gold": [{**meta["gold"][0], "doc": None}]}
    assert CG.check_qa([missing_doc], src, "s").doc_not_collected == ["G31"]


def test_draft_and_empty_clause_key_are_skipped() -> None:
    good = _by_qid("G01")
    empty = {**good, "qid": "G40", "gold": [{**good["gold"][0], "clause_key": None}]}
    report = CG.check_qa([{**good, "status": "draft"}, empty], S.FixtureSource(SOURCE), "s")
    assert report.skipped == ["G01", "G40"]
    assert report.fail_rate == 0.0


def test_over_max_fail_exits_1_and_dates_are_checked(tmp_path: Path) -> None:
    lines = [json.dumps({**_by_qid("G08"), "qid": "G0" + str(n)}) for n in range(1, 4)]
    (tmp_path / "qa.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    dates = G.parse_dates((REPO_ROOT / "tests/golden/dates/template.csv").read_bytes())[0]
    rows = [
        {
            **dates,
            "site_code": "PUB-MFDS-001",
            "skip_fields": "",
            "snippet": "개정일: 2024. 7. 15.",
            "raw_key": "raw/MFDS/MFDS-GMP-REG/" + "1" * 64 + ".html",
        },
        {
            **dates,
            "site_code": "PUB-MFDS-002",
            "skip_fields": "",
            "snippet": "없는 문구",
            "raw_key": "raw/MFDS/MFDS-GMP-REG/" + "1" * 64 + ".html",
        },
        {
            **dates,
            "site_code": "PUB-MFDS-003",
            "skip_fields": "",
            "snippet": "x",
            "raw_key": "raw/MFDS/NONE/" + "2" * 64 + ".html",
        },
        {**dates, "site_code": "PUB-MFDS-004", "enacted_date": "2026-13-01", "skip_fields": ""},
        {**dates, "site_code": "PUB-MFDS-005", "skip_fields": ""},
        {**dates, "site_code": "PUB-MFDS-005", "skip_fields": ""},
    ]
    with (tmp_path / "d.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(G.DATES_COLUMNS))
        w.writeheader()
        w.writerows(rows)
    shutil.copytree(SOURCE, tmp_path / "src")
    code = CG.main(
        ["--qa", "qa.jsonl", "--dates", "d.csv", "--source", "fixture", "--fixture-dir", "src"],
        root=tmp_path,
    )
    assert code == 1
    report = CG.check_dates(G.load_dates("d.csv", tmp_path).rows, S.FixtureSource(SOURCE), "s")
    assert report["passed"] == ["PUB-MFDS-001"]
    assert {f["site_code"]: f["reason"] for f in report["failed"]} == {
        "PUB-MFDS-002": "snippet_not_found",
        "PUB-MFDS-003": "raw_not_found",
        "PUB-MFDS-004": "format",
        "PUB-MFDS-005": "dup_site_code",
    }


def test_main_usage_errors(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert CG.main(["--source", "fixture"], root=REPO_ROOT) == 2
    assert "--fixture-dir" in capsys.readouterr().err
    args = ["--qa", "missing.jsonl", "--source", "fixture", "--fixture-dir", str(SOURCE)]
    assert CG.main(args, root=REPO_ROOT) == 2
    with pytest.raises(SystemExit):
        CG.main(["--source", "s3"])


def test_norm_is_the_citation_check_norm() -> None:
    assert S.norm is norm
    assert verify.norm is norm
    rec = {"text": "자동\u00a0장비는  정기적으로-\n교정한다", "text_html": "<td>표</td><td>셀</td>"}
    assert S.contains("자동 장비는 정기적으로교정한다", rec)
    assert S.contains("표 셀", rec)
    assert not S.contains("", rec)
    assert not S.text_contains("x", None)


def test_pick_version_rules() -> None:
    old = {"valid_from": 20210301, "valid_to": 20240801, "doc_status": "final", "v": "old"}
    new = {"valid_from": 20240801, "valid_to": S.OPEN_END, "doc_status": "final", "v": "new"}
    draft = {"valid_from": 20250101, "valid_to": S.OPEN_END, "doc_status": "draft", "v": "d"}
    assert S.pick_version([old, new, draft], None)["v"] == "new"
    assert S.pick_version([old, new], "2022-05-01")["v"] == "old"
    assert S.pick_version([old, new], "2001-01-01")["v"] == "new"
    assert S.pick_version([old], None)["v"] == "old"
    assert S.pick_version([], None) is None


def test_fixture_source_guards(tmp_path: Path) -> None:
    src = S.FixtureSource(SOURCE)
    with pytest.raises(ForbiddenError):
        src.raw_text("raw/../../../../etc/passwd")
    with pytest.raises(InvalidError):
        src.raw_text("parsed/x")
    assert src.raw_text("raw/MFDS/NONE/x.html") is None
    assert "시행일" in (src.raw_text("raw/MFDS/MFDS-GMP-REG/" + "1" * 64 + ".html") or "")
    assert src.record(KEY + "@2024-08-01")["doc_id"] == "MFDS-GMP-REG"
    (tmp_path / "clauses.json").write_text(json.dumps({"clauses": [{"text": "x"}]}), "utf-8")
    with pytest.raises(InvalidError, match="clause_key and version_id"):
        S.FixtureSource(tmp_path)
    (tmp_path / "clauses.json").write_text(json.dumps({"clauses": "x"}), "utf-8")
    with pytest.raises(InvalidError, match="list of clause records"):
        S.FixtureSource(tmp_path)
    with pytest.raises(ConfigError):
        CG.build_source("fixture", None, None)


def _raw_store() -> FakeObjectStore:
    store = FakeObjectStore()
    store.put(
        "raw/MFDS/MFDS-GMP-REG/" + "a" * 64 + ".html", b"<html><body>2024. 7. 15.</body></html>"
    )
    store.put("raw/MFDS/MFDS-GMP-REG/" + "a" * 64 + ".meta.json", b"{}")
    return store


def test_aurora_source_on_fakes() -> None:
    row = {
        "clause_ver_id": KEY + "@2024-08-01",
        "clause_key": KEY,
        "doc_id": "MFDS-GMP-REG",
        "version_id": "2024-08-01",
        "text": "지체 없이 보고",
        "text_html": None,
        "valid_from": 20240801,
        "valid_to": S.OPEN_END,
        "doc_status": "final",
        "source": "MFDS",
        "file_sha": "a" * 64,
    }
    sql = FakeSql()
    sql.on_query(r"WHERE clause_key", [row]).on_query(r"WHERE clause_ver_id", [row])
    sql.on_query(r"ORDER BY valid_from DESC", [{"source": "MFDS", "file_sha": "a" * 64}])
    src = S.AuroraSource(sql, _raw_store())
    assert src.versions(KEY) == [row]
    assert src.record(row["clause_ver_id"]) == row
    assert src.collected("MFDS-GMP-REG")
    assert "2024. 7. 15." in (src.doc_text("MFDS-GMP-REG") or "")
    assert src.raw_text("raw/MFDS/x.html") is None
    empty = FakeSql().on_query(r".", [])
    nothing = S.AuroraSource(empty, FakeObjectStore())
    assert nothing.doc_text("X") is None
    assert nothing.record("X/Y/1@2024-01-01") is None
    assert not nothing.collected("X")


def test_parsed_source_on_fakes() -> None:
    store = _raw_store()
    for vid, text in (("2021-03-01", "7일 이내"), ("2024-08-01", "지체 없이")):
        doc = {
            "doc_id": "MFDS-GMP-REG",
            "file_sha": "a" * 64,
            "clauses": [{"clause_key": KEY, "version_id": vid, "text": text}],
        }
        key = "parsed/MFDS/MFDS-GMP-REG/" + "a" * 64 + "/p-" + vid + "/clauses.json"
        store.put(key, json.dumps(doc, ensure_ascii=False).encode())
        store.put(key.replace("clauses.json", "report.json"), b"{}")
    src = S.ParsedSource(store)
    versions = src.versions(KEY)
    assert [v["valid_to"] for v in versions] == [20240801, S.OPEN_END]
    assert S.pick_version(versions, None)["text"] == "지체 없이"
    assert src.record(KEY + "@2021-03-01")["text"] == "7일 이내"
    assert src.record(KEY + "@2020-01-01") is None
    assert src.collected("MFDS-GMP-REG")
    assert not src.collected("OTHER")
    assert src.doc_text("OTHER") is None
    assert "2024. 7. 15." in (src.doc_text("MFDS-GMP-REG") or "")
    assert src.raw_text("raw/none") is None


def test_extract_text_html_and_plain() -> None:
    assert "본문" in S.extract_text(
        b"<!DOCTYPE html><html><body><p>\xeb\xb3\xb8\xeb\xac\xb8</p></body></html>"
    )
    assert S.extract_text("그냥 글".encode()) == "그냥 글"

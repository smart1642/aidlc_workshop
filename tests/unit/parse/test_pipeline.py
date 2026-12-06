"""One document end to end (07-parse-ingest-kb.md 3, 19.2): schemas, reproducibility, dates."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from ingest.collect.config import load_sources
from ingest.parse import cli, pipeline
from ingest.parse.pipeline import ParseInput, parse_document, review_lines
from rqa_common.config import Thresholds, parse_thresholds
from rqa_common.dates import DateLimits, DateResult
from rqa_common.errors import ConfigError
from tests.unit.helpers import REPO_ROOT
from tests.unit.parse import fixtures as fx
from tests.unit.parse.test_split import _boom

KST = timezone(timedelta(hours=9))
FETCHED = datetime(2026, 12, 1, 9, 0, tzinfo=KST)
SOURCES = load_sources(REPO_ROOT / "config/sources.yaml")
THRESHOLDS = parse_thresholds((REPO_ROOT / "config/thresholds.yaml").read_text(encoding="utf-8"))


def _inp(data: bytes, source: str, doc_id: str, **kw: Any) -> ParseInput:
    row = {"doc_id": doc_id, "source": source, **kw.pop("row", {})}
    return ParseInput(
        data=data,
        source=source,
        doc_id=doc_id,
        source_cfg=SOURCES.doc_cfg(source, row),
        doc_row=row,
        fetched_at=FETCHED,
        **kw,
    )


def _parse(inp: ParseInput, rules: Any, **kw: Any) -> pipeline.ParseOutput:
    return parse_document(
        inp, rules=rules, thresholds=THRESHOLDS, kordoc_engine=kw.pop("engine", _boom), **kw
    )


def _schema_ok(out: pipeline.ParseOutput) -> None:
    assert out.blocks_doc is not None
    assert not pipeline.schema_errors("blocks.schema.json", out.blocks_doc)
    assert not pipeline.schema_errors("report.schema.json", out.report)
    if out.clauses_doc is not None:
        assert not pipeline.schema_errors("clauses.schema.json", out.clauses_doc)


# Collection basis: no date in the file, so the version is the KST collection date (FETCHED) and
# the version gets review `collection_basis` (06-collect-dates.md 10.6, 07-parse-ingest-kb.md 3).
COLLECTED = ("review", ["collection_basis"], "2026-12-01", "collection")


@pytest.mark.parametrize(
    ("data", "source", "doc_id", "row", "engine", "keys", "expect"),
    [
        # API 시행일자 20240701 (basis api_field) -> version_id = effective date, no review
        (
            fx.LAW_XML,
            "LAW",
            "LAW-VIRTUAL-ACT",
            {"expected_clauses": 10},
            None,
            fx.LAW_KEYS,
            ("ok", [], "2024-07-01", "effective"),
        ),
        (
            fx.LAW_XML_UNDATED,
            "LAW",
            "LAW-VIRTUAL-ACT",
            {"expected_clauses": 2},
            None,
            fx.LAW_UNDATED_KEYS,
            COLLECTED,
        ),
        (
            b"PK\x03\x04",
            "MFDS",
            "MFDS-GMP-GUIDE",
            {"parse": {"method": "numbered"}},
            "guide",
            fx.GUIDE_KEYS,
            COLLECTED,
        ),
        (
            fx.english_pdf(),
            "EMA",
            "EMA-GMP-CH5",
            {"parse": {"method": "numbered"}},
            None,
            fx.ENGLISH_KEYS,
            COLLECTED,
        ),
        (
            fx.CFR_HTML,
            "FDA",
            "21CFR211",
            {"parse": {"method": "law_cfr"}},
            None,
            fx.CFR_KEYS,
            COLLECTED,
        ),
    ],
)
def test_outputs_pass_the_schemas_and_repeat(
    rules: Any,
    data: bytes,
    source: str,
    doc_id: str,
    row: dict[str, Any],
    engine: Any,
    keys: list[str],
    expect: tuple[str, list[str], str, str],
) -> None:
    eng = (lambda _: fx.kordoc_guide()) if engine == "guide" else _boom
    first = _parse(_inp(data, source, doc_id, row=row), rules, engine=eng)
    _schema_ok(first)
    assert first.clauses_doc is not None
    assert [c["clause_key"] for c in first.clauses_doc["clauses"]] == keys
    status, kinds, version_id, version_basis = expect
    assert (first.status, first.review_kinds) == (status, kinds), first.problems
    assert (first.version_id, first.version_basis) == (version_id, version_basis)
    assert {c["version_id"] for c in first.clauses_doc["clauses"]} == {version_id}
    again = _parse(_inp(data, source, doc_id, row=row), rules, engine=eng)
    assert again.parser_version == first.parser_version
    assert [c["text_sha"] for c in again.clauses_doc["clauses"]] == [  # type: ignore[index]
        c["text_sha"] for c in first.clauses_doc["clauses"]
    ]
    assert again.clauses_doc == first.clauses_doc


def test_clause_fields(rules: Any) -> None:
    out = _parse(_inp(fx.LAW_XML, "LAW", "LAW-VIRTUAL-ACT"), rules)
    assert out.clauses_doc is not None
    by_key = {c["clause_key"]: c for c in out.clauses_doc["clauses"]}
    c4 = by_key["LAW/LAW-VIRTUAL-ACT/제4조"]
    # API fields win (06 10.2 basis 1): 시행일자 -> version_id, 공포일자 -> published_at
    assert c4["clause_ver_id"] == "LAW/LAW-VIRTUAL-ACT/제4조@2024-07-01"
    assert c4["version_basis"] == "effective"
    assert (c4["published_at"], c4["effective_at"]) == ("2024-01-05", "2024-07-01")
    # this version's own 부칙 proviso "제4조 및 제5조 ... 2025년 1월 1일부터" (07 4.3)
    assert c4["effective_override"] == "2025-01-01"
    assert by_key["LAW/LAW-VIRTUAL-ACT/제1조"]["effective_override"] is None
    assert c4["lang"] == "ko"
    assert c4["section_path"] == ["가상 의약품 관리법", "제2장 제조", "제4조(제조 기준)"]
    assert c4["number"] == "제4조"
    assert c4["file_sha"] == out.clauses_doc["file_sha"] == out.blocks_doc["file_sha"]  # type: ignore[index]
    assert c4["text_sha"].startswith("sha256:")
    assert by_key["LAW/LAW-VIRTUAL-ACT/제3조"]["is_deleted"] is True
    assert out.clauses_doc["method"] == "law_kr"


def test_final_dates_use_collect_inputs_and_number_same_dates(
    rules: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, Any] = {}

    def fake(source_cfg: Any, doc_row: Any, **kw: Any) -> DateResult:
        seen.update(kw, doc_row=dict(doc_row))
        return DateResult(
            effective_date="2024-07-01",
            published_at="2024-01-05",
            date_basis="api_field",
            version_basis="effective",
        )

    monkeypatch.setattr(pipeline, "identify_dates", fake)
    prior = [
        {"version_id": "2024-07-01"},
        {"version_id": "2024-07-01.r2"},
        {"version_id": "2023-01-01"},
    ]
    out = _parse(
        _inp(
            fx.LAW_XML,
            "LAW",
            "LAW-VIRTUAL-ACT",
            file_name="law.xml",
            page_html="<p>x</p>",
            prior_versions=prior,
        ),
        rules,
    )
    assert out.version_id == "2024-07-01.r3"
    assert out.version_basis == "effective"
    assert out.status == "ok", out.problems
    assert out.effective_at == "2024-07-01"
    assert seen["file_name"] == "law.xml"
    assert seen["page_html"] == "<p>x</p>"
    assert seen["fetched_at"] == FETCHED
    assert seen["suspect_block"] is False
    assert seen["limits"] == DateLimits.from_thresholds(THRESHOLDS)
    assert seen["api_fields"]["promulgation_no"] == "20001"
    assert seen["text_head"].startswith("가상 의약품 관리법")
    assert seen["text_tail"] is None
    assert seen["doc_row"]["doc_id"] == "LAW-VIRTUAL-ACT"


def test_final_dates_cut_the_text_with_the_thresholds_like_collect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, Any] = {}

    def fake(source_cfg: Any, doc_row: Any, **kw: Any) -> DateResult:
        seen.update(kw)
        return DateResult()

    monkeypatch.setattr(pipeline, "identify_dates", fake)
    inp = _inp(fx.LAW_XML, "LAW", "LAW-VIRTUAL-ACT")
    text = pipeline.date_text(inp.data, "xml", inp.source_cfg, None)
    small = Thresholds({**THRESHOLDS, "dates.text_head_chars": 10, "dates.text_tail_chars": 5})
    pipeline.final_dates(inp, "xml", None, small)
    assert (seen["text_head"], seen["text_tail"]) == (text[:10], text[-5:])
    assert seen["limits"].text_head_chars == 10
    # a body shorter than head + tail: no tail (same cut as collect, rqa_common.dates.split_text)
    big = Thresholds({**THRESHOLDS, "dates.text_head_chars": len(text), "dates.text_tail_chars": 1})
    pipeline.final_dates(inp, "xml", None, big)
    assert (seen["text_head"], seen["text_tail"]) == (text, None)
    # the dates.* start values are required, as in collect
    with pytest.raises(ConfigError, match=r"dates\.text_head_chars"):
        pipeline.final_dates(
            inp,
            "xml",
            None,
            Thresholds({k: v for k, v in THRESHOLDS.items() if k != "dates.text_head_chars"}),
        )


def test_adapter_failure_and_invalid_doc_fail_the_version(rules: Any) -> None:
    out = _parse(
        _inp(b"PK\x03\x04junk", "MFDS", "MFDS-X", row={"parse": {"method": "numbered"}}), rules
    )
    assert out.status == "failed"
    assert out.blocks_doc is None
    assert out.clauses_doc is None
    assert ("parse_below", "adapter_failed") in out.problems
    assert not pipeline.schema_errors("report.schema.json", out.report)
    # a duplicate key: blocks and report, no clauses
    dup = "<html><body><p>제1조 a.</p><p>제1조 b.</p></body></html>".encode()
    out = _parse(_inp(dup, "MFDS", "MFDS-Y", row={"parse": {"method": "law_kr"}}), rules)
    assert out.status == "failed"
    assert out.blocks_doc is not None
    assert out.clauses_doc is None
    assert ("parse_below", "duplicate_key") in out.problems


def test_review_lines(rules: Any) -> None:
    dated = _parse(_inp(fx.LAW_XML, "LAW", "LAW-VIRTUAL-ACT"), rules)
    assert (
        review_lines(
            dated,
            run_id="ingest-2026-12-01",
            doc_id="LAW-VIRTUAL-ACT",
            file_sha="a" * 64,
            source_url=None,
        )
        == []
    )
    out = _parse(_inp(fx.LAW_XML_UNDATED, "LAW", "LAW-VIRTUAL-ACT"), rules)
    lines = review_lines(
        out,
        run_id="ingest-2026-12-01",
        doc_id="LAW-VIRTUAL-ACT",
        file_sha="a" * 64,
        source_url=None,
    )
    assert [ln["kind"] for ln in lines] == ["collection_basis"]
    again = review_lines(
        out,
        run_id="ingest-2026-12-01",
        doc_id="LAW-VIRTUAL-ACT",
        file_sha="a" * 64,
        source_url=None,
    )
    assert lines[0]["id"] == again[0]["id"]
    assert lines[0]["payload"]["target"] == "LAW-VIRTUAL-ACT@2026-12-01"


# --- CLI ----------------------------------------------------------------------------------------


@pytest.fixture
def workdir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for rel in ("config", "contracts"):
        shutil.copytree(REPO_ROOT / rel, tmp_path / rel)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(tmp_path))
    return tmp_path


def _cli(
    workdir: Path, capsys: pytest.CaptureFixture[str], *extra: str
) -> tuple[int, dict[str, Any]]:
    code = cli.main(
        [
            "law.xml",
            "--source",
            "LAW",
            "--doc-id",
            "LAW-VIRTUAL-ACT",
            "--out",
            "o",
            "--fetched-at",
            FETCHED.isoformat(),
            "--no-kordoc",
            *extra,
        ]
    )
    return code, json.loads(capsys.readouterr().out)


def test_cli_writes_three_valid_files_twice_the_same(
    workdir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (workdir / "law.xml").write_bytes(fx.LAW_XML)
    code, summary = _cli(workdir, capsys)
    assert code == 0
    target = Path(summary["out"])
    assert target.is_relative_to(workdir / "o" / "parsed" / "LAW" / "LAW-VIRTUAL-ACT")
    files = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in target.iterdir()}
    assert set(files) == {"blocks.json", "clauses.json", "report.json"}
    for name, doc in files.items():
        assert not pipeline.schema_errors(name.replace(".json", ".schema.json"), doc)
    first = files["clauses.json"]
    code, again = _cli(workdir, capsys)
    assert again["parser_version"] == summary["parser_version"]
    second = json.loads((Path(again["out"]) / "clauses.json").read_text(encoding="utf-8"))
    assert [c["text_sha"] for c in second["clauses"]] == [c["text_sha"] for c in first["clauses"]]


def test_cli_refuses_paths_outside_and_reports_errors(
    workdir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (workdir / "law.xml").write_bytes(fx.LAW_XML)
    with pytest.raises(SystemExit, match="working folder"):
        cli.main(["../x.xml", "--source", "LAW", "--doc-id", "LAW-1"])
    with pytest.raises(SystemExit, match="working folder"):
        cli.main(["law.xml", "--source", "LAW", "--doc-id", "LAW-1", "--out", "/"])
    with pytest.raises(SystemExit, match="belongs to source"):
        cli.main(["law.xml", "--source", "MFDS", "--doc-id", "LAW-PHARM-ACT"])
    with pytest.raises(SystemExit, match="time zone"):
        cli.main(
            [
                "law.xml",
                "--source",
                "LAW",
                "--doc-id",
                "LAW-1",
                "--fetched-at",
                "2026-12-01T09:00:00",
            ]
        )
    (workdir / "config/clause_rules.yaml").write_text("methods: {}\n", encoding="utf-8")
    assert cli.main(["law.xml", "--source", "LAW", "--doc-id", "LAW-1"]) == 2
    assert "clause_rules" in capsys.readouterr().err

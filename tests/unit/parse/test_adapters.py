"""Adapters -> blocks that pass contracts/blocks.schema.json (07-parse-ingest-kb.md 2 · 19.2)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from ingest.parse.adapters import detect_format, run_adapter
from ingest.parse.adapters.api_xml import parse_api_xml
from ingest.parse.adapters.html import parse_html
from ingest.parse.adapters.kordoc import blocks_from_kordoc, engine_version, parse_kordoc
from ingest.parse.adapters.pdfplumber import page_char_counts, parse_pdfplumber
from ingest.parse.blocks import AdapterError, BlockList, read_table, table_shape
from tests.unit.helpers import CONTRACTS, load_json
from tests.unit.parse import fixtures as fx
from tests.unit.parse.pdfgen import make_pdf

jsonschema = pytest.importorskip("jsonschema")
BLOCKS_SCHEMA = load_json(CONTRACTS / "blocks.schema.json")


def _valid(blocks: list[dict[str, Any]]) -> None:
    doc = {
        "schema_version": "1.0",
        "doc_id": "X-1",
        "file_sha": "0" * 64,
        "parser_version": "p",
        "blocks": blocks,
    }
    errors = [e.message for e in jsonschema.Draft202012Validator(BLOCKS_SCHEMA).iter_errors(doc)]
    assert not errors, errors
    ids = [b["block_id"] for b in blocks]
    assert len(ids) == len(set(ids))


def test_law_xml_blocks_dates_and_addenda() -> None:
    out = parse_api_xml(fx.LAW_XML)
    _valid(out.blocks)
    assert out.adapter == "api_xml"
    assert out.labelled
    assert out.title == "가상 의약품 관리법"
    assert out.api_fields == {
        "effective_date": "2024-07-01",
        "published_at": "2024-01-05",
        "promulgation_no": "20001",
        "revision_kind": "일부개정",
    }
    heads = [(b["text"], b["number_label"]) for b in out.blocks if b["type"] == "heading"]
    assert ("제1조(목적)", "제1조") in heads
    assert ("제3조의2(보고)", "제3조의2") in heads
    assert ("제1장 총칙", None) in heads
    assert ("부칙 <제17001호, 2020. 3. 10.>", "부칙") in heads
    assert ("부칙 <제20001호, 2024. 1. 5.>", "부칙") in heads
    assert ("[별표 1] 가상 시설 기준", "별표1") in heads
    assert ("[별지 제3호서식] 가상 신고서", "서식3") in heads
    texts = [b["text"] for b in out.blocks]
    assert "이 법은 가상 의약품의 관리에 필요한 사항을 정한다." in texts
    assert "삭제 <2023. 3. 1.>" in texts
    item = next(b for b in out.blocks if b["text"].startswith("가. 고형"))
    assert item["type"] == "list_item"
    assert item["number_label"] == "가."
    assert {b["page"] for b in out.blocks} == {1}


def test_admrul_xml() -> None:
    out = parse_api_xml(fx.ADMRUL_XML)
    _valid(out.blocks)
    assert out.title == "가상 제조관리 고시"
    assert out.api_fields["published_at"] == "2024-08-01"
    assert out.api_fields["promulgation_no"] == "2024-30"
    labels = [b["number_label"] for b in out.blocks if b["type"] == "heading"]
    assert labels == [None, "제1조", "제2조", "제12조의2", "부칙"]
    head = next(b for b in out.blocks if b["number_label"] == "부칙")
    assert head["text"] == "부칙 <제2024-30호, 2024. 8. 1.>"


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"<?xml version='1.0'?><other/>", "unknown API body"),
        (b"<?xml version='1.0'?><broken", "unreadable XML"),
        ("<?xml version='1.0'?><법령><기본정보/></법령>".encode(), "no articles"),
    ],
)
def test_api_xml_errors(data: bytes, reason: str) -> None:
    with pytest.raises(AdapterError, match=reason):
        parse_api_xml(data)


def test_api_xml_rejects_entities() -> None:
    bomb = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><x>&a;</x>'
    with pytest.raises(AdapterError):
        parse_api_xml(bomb)


def test_kordoc_result_to_blocks() -> None:
    out = blocks_from_kordoc(fx.kordoc_guide())
    _valid(out.blocks)
    assert out.title == "가상 제조 가이드"
    assert out.pages == 2
    assert not out.labelled
    kinds = [b["type"] for b in out.blocks]
    assert kinds.count("table") == 1
    assert kinds.count("caption") == 1
    table = next(b for b in out.blocks if b["type"] == "table")
    assert table["table"] == (
        '<table><tr><th>구역</th><th>등급</th></tr><tr><td rowspan="2">작업실</td><td>A</td></tr>'
        "<tr><td>B</td></tr></table>"
    )
    assert table["text"] == "구역 | 등급\n작업실 | A\nB"
    assert table["page"] == 2
    assert any(b["text"] == "1) 책임자는 교육을 받는다." for b in out.blocks)
    assert all(b["src"]["adapter"] == "kordoc" for b in out.blocks)


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        ({"success": False, "code": "ENCRYPTED"}, "ENCRYPTED"),
        ({"success": False}, "PARSE_ERROR"),
        ({"success": True, "blocks": [{"type": "image"}]}, "no text blocks"),
    ],
)
def test_kordoc_failures(raw: dict[str, Any], reason: str) -> None:
    with pytest.raises(AdapterError, match=reason):
        blocks_from_kordoc(raw)


def test_parse_kordoc_uses_the_given_engine() -> None:
    seen: list[bytes] = []

    def engine(data: bytes) -> dict[str, Any]:
        seen.append(data)
        return fx.kordoc_guide()

    out = parse_kordoc(b"PK\x03\x04fake", engine)
    assert seen == [b"PK\x03\x04fake"]
    assert out.blocks


def test_engine_version_is_pinned(tmp_path: Any) -> None:
    assert engine_version()[0].isdigit()
    loose = tmp_path / "package.json"
    loose.write_text(json.dumps({"dependencies": {"kordoc": "^4.25.0"}}), encoding="utf-8")
    with pytest.raises(AdapterError, match="exact"):
        engine_version(loose)
    with pytest.raises(AdapterError, match="not pinned"):
        engine_version(tmp_path / "missing.json")


def test_pdfplumber_lines_headings_and_scan_pages() -> None:
    data = make_pdf([*fx.ENGLISH_PAGES, []])
    out = parse_pdfplumber(data, scan_min_chars=20)
    _valid(out.blocks)
    assert out.pages == 4
    assert out.scan_pages == [4]
    heads = [(b["text"], b["level"]) for b in out.blocks if b["type"] == "heading"]
    assert ("Chapter 5 Production", 1) in heads
    assert ("References", 2) in heads
    texts = [b["text"] for b in out.blocks]
    assert "5.1 Production should be performed by competent people." in texts
    assert "The batch should be held for 2 hours before release." in texts
    assert {b["page"] for b in out.blocks} == {1, 2, 3}
    assert page_char_counts(data)[3] == 0


def test_pdfplumber_rejects_garbage() -> None:
    with pytest.raises(AdapterError):
        parse_pdfplumber(b"%PDF-1.4 garbage")
    with pytest.raises(AdapterError):
        page_char_counts(b"not a pdf")


def test_html_blocks() -> None:
    out = parse_html(fx.HTML_PAGE.decode())
    _valid(out.blocks)
    assert out.title == "Virtual notice"
    got = [(b["type"], b["text"]) for b in out.blocks if b["type"] != "table"]
    assert got == [
        ("heading", "Virtual notice"),
        ("paragraph", "First paragraph & more."),
        ("paragraph", "Loose text in a div."),
        ("list_item", "Item one"),
        ("list_item", "Item two"),
        ("caption", "Table A"),
    ]
    table = next(b for b in out.blocks if b["type"] == "table")
    assert table["table"] == (
        '<table><tr><th colspan="2">Head</th></tr><tr><td rowspan="2">L</td><td>R1</td></tr>'
        "<tr><td>R2</td></tr></table>"
    )
    with pytest.raises(AdapterError):
        parse_html("<html><script>x</script></html>")


def test_run_adapter_dispatch_and_pdf_fallback() -> None:
    assert detect_format(fx.LAW_XML) == "xml"
    assert run_adapter(fx.LAW_XML).adapter == "api_xml"
    assert run_adapter(fx.HTML_PAGE).adapter == "html"
    assert (
        run_adapter(b"PK\x03\x04x", kordoc_engine=lambda d: fx.kordoc_guide()).adapter == "kordoc"
    )
    pdf = make_pdf([*fx.ENGLISH_PAGES, []])

    def broken(data: bytes) -> dict[str, Any]:
        return {"success": False, "code": "PARSE_ERROR"}

    out = run_adapter(pdf, kordoc_engine=broken, scan_min_chars=20)
    assert out.adapter == "pdfplumber"
    assert out.scan_pages == [4]

    def pdf_engine(data: bytes) -> dict[str, Any]:
        return {
            "success": True,
            "pageCount": 4,
            "blocks": [
                {"type": "paragraph", "text": "5.1 Text on page one.", "pageNumber": 1},
                {"type": "paragraph", "text": "Noise on the scan page.", "pageNumber": 4},
            ],
        }

    out = run_adapter(pdf, kordoc_engine=pdf_engine, scan_min_chars=20)
    assert out.adapter == "kordoc"
    assert out.scan_pages == [4]
    assert [b["page"] for b in out.blocks] == [1]


def test_run_adapter_errors() -> None:
    with pytest.raises(AdapterError, match="unknown file format"):
        run_adapter(b"\x00\x01binary")
    with pytest.raises(AdapterError, match="no adapter"):
        run_adapter(b"x", fmt="docx")


def test_block_list_and_tables() -> None:
    bl = BlockList("html")
    assert bl.add("paragraph", "   ") is None
    first = bl.add("paragraph", "a  b\n\n c ")
    assert first is not None
    assert first["text"] == "a b\nc"
    assert first["block_id"] == "b0001"
    with pytest.raises(ValueError, match="word"):
        BlockList("word")
    rows = read_table('<table><tr><td colspan="2">x</td></tr><tr><td>a</td><td>b</td></tr></table>')
    assert table_shape(rows) == (True, False)
    bad = read_table("<table><tr><td>a</td><td>b</td></tr><tr><td>c</td></tr></table>")
    assert table_shape(bad) == (False, True)
    spans = read_table(
        '<table><tr><td rowspan="2">a</td><td>b</td></tr><tr><td>c</td></tr></table>'
    )
    assert table_shape(spans) == (True, False)


def test_sdk_engine_starts_once_and_replaces_a_broken_worker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import kordoc

    from ingest.parse.adapters import kordoc as adapter

    events: list[str] = []

    class Result:
        def __init__(self) -> None:
            self.raw = {"success": True, "blocks": []}

    class Client:
        def __init__(self, **kwargs: Any) -> None:
            events.append("new " + str(kwargs["request_timeout"]))

        def start(self) -> Client:
            events.append("start")
            return self

        def parse_bytes(self, data: bytes, **opts: Any) -> Result:
            assert opts == {"ocr": False, "images": False}
            if data == b"crash":
                raise kordoc.KordocWorkerCrashed("gone")
            return Result()

        def close(self) -> None:
            events.append("close")

    monkeypatch.setattr(kordoc, "KordocClient", Client)
    monkeypatch.setattr(adapter, "_CLIENT", None)
    monkeypatch.setenv("RQA_KORDOC_TIMEOUT_S", "5")
    assert adapter.sdk_engine(b"a") == {"success": True, "blocks": []}
    assert adapter.sdk_engine(b"b")["success"]
    with pytest.raises(AdapterError, match="KordocWorkerCrashed"):
        adapter.sdk_engine(b"crash")
    assert adapter._CLIENT is None
    adapter.sdk_engine(b"c")
    assert events == ["new 5.0", "start", "close", "new 5.0", "start"]

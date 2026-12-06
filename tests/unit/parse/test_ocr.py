"""Q06 scan pages: Textract conversion, the OCR merge and the handler's OCR steps (07 14, PI-10).

Every Textract response is a hand-written fake (tests/unit/parse/textract_fake.py); nothing calls
Textract or AWS (S3 / DynamoDB are moto).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from ingest.collect.config import load_sources
from ingest.parse import handler as h
from ingest.parse.adapters import run_adapter, scan_pages, with_ocr
from ingest.parse.adapters.textract import (
    FORMAT,
    blocks_from_textract,
    merge_output,
    page_confidence,
    read_doc,
    scan_pdf,
)
from ingest.parse.blocks import AdapterError, AdapterOutput, read_table, table_shape
from ingest.parse.pipeline import ParseInput, parse_document
from rqa_common import ids
from rqa_common.config import parse_thresholds
from rqa_common.s3keys import ocr_key
from tests.unit.helpers import REPO_ROOT
from tests.unit.parse import textract_fake as tf
from tests.unit.parse.pdfgen import make_pdf
from tests.unit.parse.test_split import _boom

KST = timezone(timedelta(hours=9))
THRESHOLDS = parse_thresholds((REPO_ROOT / "config/thresholds.yaml").read_text(encoding="utf-8"))
SOURCES = load_sources(REPO_ROOT / "config/sources.yaml")
TEXT_PAGE = [
    (16, "Guideline on virtual storage"),
    (11, "1. Scope"),
    (11, "1.1 This guideline covers the storage of virtual materials in every site."),
    (11, "2. Rooms"),
    (11, "2.1 Each room has a written limit for temperature and humidity values."),
]


def _pdf() -> bytes:
    """Page 1 text, page 2 without text (a scan page for the character count)."""
    return make_pdf([TEXT_PAGE, []])


def _ocr_doc(conf: float = 95.0) -> dict[str, Any]:
    return merge_output([tf.scan_page_response(conf)], [2], "job-1")


# --- adapter -------------------------------------------------------------------------------------


def test_merge_output_maps_pages_and_rejects_bad_parts() -> None:
    doc = _ocr_doc()
    assert doc["format"] == FORMAT
    assert doc["pages"] == [2]
    assert doc["job_id"] == "job-1"
    assert {b["Page"] for b in doc["blocks"]} == {2}
    with pytest.raises(AdapterError, match=r"outside scan\.pdf"):
        merge_output([tf.response(tf.layout("LAYOUT_TEXT", ["x"], 2), 2)], [5], "j")
    failed = dict(tf.scan_page_response(), JobStatus="FAILED")
    with pytest.raises(AdapterError, match="job status"):
        merge_output([failed], [2], "j")


def test_blocks_from_textract_types_confidence_and_merged_table() -> None:
    blocks = blocks_from_textract(_ocr_doc())
    kinds = [(b["type"], b["text"].split("\n")[0]) for b in blocks]
    assert kinds[0] == ("heading", "3. Storage")
    assert kinds[1] == ("paragraph", "3.1 Materials are stored in a dry room")
    assert ("header_footer", "2") in kinds
    assert all(b["src"]["adapter"] == "textract" and b["page"] == 2 for b in blocks)
    assert all(b["ocr_conf"] is not None for b in blocks)
    table = next(b for b in blocks if b["type"] == "table")
    rows = read_table(table["table"])
    assert rows[0][0].header
    assert [c.text for c in rows[1]] == ["A", "25 C"]
    merged = tf.response(tf.table([["H1", "H2"], ["a", "b"], ["", "c"]], 1, merge=(2, 3, 1, 1)), 1)
    doc = merge_output([merged], [1], "j")
    html = next(b for b in blocks_from_textract(doc) if b["type"] == "table")["table"]
    assert 'rowspan="2"' in html
    assert table_shape(read_table(html)) == (True, False)


def test_page_without_layout_gives_lines_and_lists_give_items() -> None:
    lines = tf._line("A plain line of text", 1, 70.0) + tf._line("Second line here", 1, 80.0)
    doc = merge_output([tf.response(lines, 1)], [4], "j")
    blocks = blocks_from_textract(doc)
    assert [b["text"] for b in blocks] == ["A plain line of text", "Second line here"]
    assert page_confidence(doc) == {4: 75.0}
    items = tf.layout("LAYOUT_TEXT", ["first item"], 1) + tf.layout("LAYOUT_TEXT", ["second"], 1)
    heads = [b["Id"] for b in items if b["BlockType"] == "LAYOUT_TEXT"]
    lst = {"BlockType": "LAYOUT_LIST", "Id": "list-1", "Page": 1, "Confidence": 90.0,
           "Relationships": [{"Type": "CHILD", "Ids": heads}]}  # fmt: skip
    doc = merge_output([tf.response([lst, *items], 1)], [1], "j")
    assert [(b["type"], b["text"]) for b in blocks_from_textract(doc)] == [
        ("list_item", "first item"),
        ("list_item", "second"),
    ]


def test_read_doc_and_scan_pdf() -> None:
    doc = _ocr_doc()
    assert read_doc(json.dumps(doc).encode()) == doc
    with pytest.raises(AdapterError):
        read_doc(b'{"format": "other"}')
    with pytest.raises(AdapterError):
        read_doc(b"\xff not json")
    import pypdfium2 as pdfium

    cut = scan_pdf(make_pdf([TEXT_PAGE, [], TEXT_PAGE]), [2])
    assert len(pdfium.PdfDocument(cut)) == 1
    with pytest.raises(AdapterError):
        scan_pdf(b"not a pdf", [1])


def test_run_adapter_puts_ocr_blocks_in_page_order() -> None:
    data = _pdf()
    assert scan_pages(data) == [2]
    plain = run_adapter(data, kordoc_engine=_boom)
    assert plain.scan_pages == [2]
    assert plain.ocr_pages == []
    out = run_adapter(data, kordoc_engine=_boom, ocr_doc=_ocr_doc())
    assert out.ocr_pages == [2]
    assert [b["page"] for b in out.blocks] == sorted(b["page"] for b in out.blocks)
    assert [b["block_id"] for b in out.blocks] == [
        "b" + str(i).zfill(4) for i in range(1, len(out.blocks) + 1)
    ]
    assert {b["src"]["adapter"] for b in out.blocks} == {"pdfplumber", "textract"}


def test_with_ocr_ignores_pages_textract_did_not_read() -> None:
    out = AdapterOutput(blocks=[], adapter="pdfplumber", scan_pages=[7])
    assert with_ocr(out, _ocr_doc()).ocr_pages == []
    assert with_ocr(out, None) is out


# --- pipeline ------------------------------------------------------------------------------------


def _inp(data: bytes, **kw: Any) -> ParseInput:
    row = {"doc_id": "EMA-VIRTUAL-STORE", "source": "EMA", "parse": {"method": "numbered"}}
    return ParseInput(
        data=data,
        source="EMA",
        doc_id="EMA-VIRTUAL-STORE",
        source_cfg=SOURCES.doc_cfg("EMA", row),
        doc_row=row,
        fetched_at=datetime(2026, 12, 1, 9, tzinfo=KST),
        **kw,
    )


def _parse(inp: ParseInput, rules: Any) -> Any:
    return parse_document(inp, rules=rules, thresholds=THRESHOLDS, kordoc_engine=_boom)


def test_scan_page_with_ocr_is_parsed_and_reported(rules: Any) -> None:
    out = _parse(_inp(_pdf(), ocr_doc=_ocr_doc()), rules)
    keys = [c["clause_key"].split("/", 2)[2] for c in out.clauses_doc["clauses"]]
    assert set(keys) == {"1.1", "2.1", "3.1", "3.2"}  # title-only 1. 2. 3. stay in the path
    assert out.report["scan_pages"] == [2]
    assert ("parse_below", "scan_pages") not in out.problems
    assert "ocr_low_conf" not in out.review_kinds
    assert any(c["tables"] for c in out.clauses_doc["clauses"])


def test_low_confidence_and_missing_ocr_go_to_review(rules: Any) -> None:
    low = _parse(_inp(_pdf(), ocr_doc=_ocr_doc(conf=40.0)), rules)
    assert ("ocr_low_conf", "pages:2") in low.problems
    none = _parse(_inp(_pdf()), rules)
    assert ("parse_below", "scan_pages") in none.problems
    assert none.report["scan_pages"] == [2]


# --- handler (moto) ------------------------------------------------------------------------------


@pytest.fixture
def deps(monkeypatch: pytest.MonkeyPatch) -> Iterator[h.Deps]:
    pytest.importorskip("moto")
    from rqa_common.adapters.dynamodb import DynamoRegistry
    from rqa_common.adapters.s3 import S3ObjectStore
    from tests.unit.moto_aws import data_stack

    with data_stack(monkeypatch):
        from ingest.parse.rules import load_rules

        yield h.Deps(
            store=S3ObjectStore(),
            registry=DynamoRegistry(),
            cfg=SOURCES,
            thresholds=THRESHOLDS,
            rules=load_rules(),
            kordoc_engine=_boom,
        )


def _item(deps: h.Deps, data: bytes) -> dict[str, Any]:
    sha = ids.file_sha(data)
    key = "raw/EMA/EMA-VIRTUAL-STORE/" + sha + ".pdf"
    deps.store.put(key, data)
    meta_key = key.removesuffix(".pdf") + ".meta.json"
    deps.store.put(meta_key, json.dumps({"fetched_at": "2026-12-10T01:02:03Z"}).encode())
    return {"source": "EMA", "doc_id": "EMA-VIRTUAL-STORE", "s3_key": key, "meta_key": meta_key,
            "file_sha": sha, "content_hash": "c1", "version_id_provisional": "2026-12-10",
            "action": "ingest", "doc_status": "final"}  # fmt: skip


def _event(item: dict[str, Any], **kw: Any) -> dict[str, Any]:
    return {"item": item, "ingest_run_id": "ingest-2026-12-10", "group": [item], **kw}


def test_handler_asks_for_ocr_then_parses_and_reuses_the_result(deps: h.Deps) -> None:
    item = _item(deps, _pdf())
    ask = h.run(_event(item, ocr=True), deps)
    assert ask["status"] == "needs_ocr"
    base = "parsed/EMA/EMA-VIRTUAL-STORE/" + item["file_sha"] + "/_ocr/"
    assert ask["ocr"] == {"input_key": base + "scan.pdf", "output_prefix": base + "out",
                          "scan_pages": [2]}  # fmt: skip
    assert ask["event"]["item"] == item
    assert deps.store.exists(base + "scan.pdf")
    # Textract OutputConfig files (fake): {prefix}/{job}/1 + the access check object
    deps.store.put(base + "out/job-9/1", json.dumps(tf.scan_page_response()).encode())
    deps.store.put(base + "out/job-9/.s3_access_check", b"")
    out = h.run(_event(item, ocr=True, ocr_job_id="job-9"), deps)
    assert out["status"] in ("ok", "review")
    assert out["clause_count"] == 4
    key = ocr_key("EMA", "EMA-VIRTUAL-STORE", item["file_sha"])
    saved = json.loads(deps.store.get(key))
    assert saved["job_id"] == "job-9"
    assert saved["pages"] == [2]
    # a new parse of the same file (results removed): textract.json is read, no new OCR request
    for k in list(deps.store.list(out["parsed_prefix"])):
        deps.store.delete(k)
    again = h.run(_event(item, ocr=True), deps)
    assert again["status"] != "needs_ocr"
    assert again["clause_count"] == out["clause_count"]


def test_handler_without_ocr_or_after_a_failed_job(deps: h.Deps) -> None:
    item = _item(deps, _pdf())
    off = h.run(_event(item), deps)  # no `ocr` flag (CLI / old state machine): phase 1 behavior
    assert off["status"] == "review"
    assert "parse_below" in off["review_kinds"]
    for k in list(deps.store.list(off["parsed_prefix"])):
        deps.store.delete(k)
    failed = h.run(_event(item, ocr=True, ocr_failed=True), deps)
    assert failed["status"] == "review"
    assert "parse_below" in failed["review_kinds"]
    for k in list(deps.store.list(failed["parsed_prefix"])):
        deps.store.delete(k)
    broken = h.run(_event(item, ocr=True, ocr_job_id="missing"), deps)  # no output files
    assert broken["status"] == "review"
    assert not deps.store.exists(ocr_key("EMA", "EMA-VIRTUAL-STORE", item["file_sha"]))


def test_handler_does_not_ask_for_text_files(deps: h.Deps) -> None:
    data = make_pdf([TEXT_PAGE])
    item = _item(deps, data)
    out = h.run(_event(item, ocr=True), deps)
    assert out["status"] != "needs_ocr"
    assert h.job_parts(deps.store, "nothing/") == []

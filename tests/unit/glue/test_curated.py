"""glue/curated_build.py pieces, headers and sidecars (07-parse-ingest-kb.md 11, PI-07)."""

from __future__ import annotations

import dataclasses
import json
from typing import Any

import pytest

from glue import curated_build as C
from glue.model import plan_document
from rqa_common import s3keys
from rqa_common.adapters.fake import FakeObjectStore
from rqa_common.errors import InvalidError
from tests.unit.glue.temporal import NAMES, doc_facts, load, plan_for, version_doc
from tests.unit.helpers import REPO_ROOT

pytestmark = pytest.mark.py39

SCHEMA = json.loads((REPO_ROOT / "contracts" / "kb_metadata.schema.json").read_text("utf-8"))


def sidecars(name: str) -> list[dict[str, Any]]:
    files = C.build_files(plan_for(name))
    return [json.loads(f.data) for f in files if f.key.endswith(s3keys.METADATA_SUFFIX)]


@pytest.mark.parametrize("name", NAMES)
def test_every_sidecar_matches_the_contract_and_the_window(name: str) -> None:
    jsonschema = pytest.importorskip("jsonschema")  # not in the Python 3.9 venv
    plan = plan_for(name)
    files = C.build_files(plan)
    assert len(files) % 2 == 0
    for meta in sidecars(name):
        jsonschema.validate(meta, SCHEMA)
        attrs = meta["metadataAttributes"]
        win = plan.cwin[(attrs["clause_key"], attrs["version"])]
        assert (attrs["valid_from"], attrs["valid_to"]) == (win.valid_from, win.valid_to)
    for f in files:
        if not f.key.endswith(s3keys.METADATA_SUFFIX):
            assert any(g.key == s3keys.curated_meta_key(f.key) for g in files)


def test_deleted_articles_leave_no_curated_files() -> None:
    fx = load("insert_middle")
    v = version_doc(fx, "v1")
    gone = dict(v.clauses[1], is_deleted=True, text="삭제")
    plan = plan_document(doc_facts(fx), [dataclasses.replace(v, clauses=[v.clauses[0], gone])])
    cvids = {f.clause_ver_id for f in C.build_files(plan)}
    assert cvids == {v.clauses[0]["clause_ver_id"]}


def test_published_at_only_when_known() -> None:
    draft = sidecars("draft")
    assert {m["metadataAttributes"]["published_at"] for m in draft} == {20250501, 20260801}
    assert {m["metadataAttributes"]["doc_status"] for m in draft} == {"final", "draft"}
    assert all("published_at" not in m["metadataAttributes"] for m in sidecars("late_clause"))


def test_codes_and_dup_group_in_the_sidecar() -> None:
    # Q11 (D-075 · D-130 · D-131): codes = clause_codes(number), dup_group = dup_group(title)
    from rqa_common import codes

    plan = plan_for("renumbered")
    for meta in sidecars("renumbered"):
        attrs = meta["metadataAttributes"]
        clause = next(
            c
            for v in plan.versions
            for c in v.clauses
            if c["clause_ver_id"] == attrs["clause_ver_id"]
        )
        assert attrs["codes"] == codes.clause_codes(clause["number"])
        assert attrs["dup_group"] == codes.dup_group(plan.doc.title)
        assert attrs["dup_group"].startswith("title:")
    fx = load("insert_middle")
    v = version_doc(fx, "v1")
    bare = [dict(c, number=None) for c in v.clauses]
    facts = dataclasses.replace(doc_facts(fx), title="ab")  # too short for a dup_group
    plan = plan_document(facts, [dataclasses.replace(v, clauses=bare)])
    for f in C.build_files(plan):
        if f.key.endswith(s3keys.METADATA_SUFFIX):
            attrs = json.loads(f.data)["metadataAttributes"]
            assert "codes" not in attrs
            assert "dup_group" not in attrs
    ich = dataclasses.replace(doc_facts(fx), title="ICH Q7 Fake GMP guide")
    plan = plan_document(ich, [v])
    metas = [
        json.loads(f.data) for f in C.build_files(plan) if f.key.endswith(s3keys.METADATA_SUFFIX)
    ]
    assert {m["metadataAttributes"]["dup_group"] for m in metas} == {"ich:Q7"}


def test_header_and_markdown_table() -> None:
    files = C.build_files(plan_for("draft"))
    txt = next(f for f in files if "2026-08-01" in f.key and f.key.endswith(".txt")).data.decode()
    assert txt.startswith("[FDA | Fake draft guidance | 2026-08-01 발행 | ")
    assert "| A | B |" in txt
    assert "| x | 2 |" in txt  # rowspan expanded
    eff = next(f for f in C.build_files(plan_for("insert_middle")) if f.key.endswith(".txt"))
    assert " 시행 | " in eff.data.decode()
    coll = next(
        f for f in C.build_files(plan_for("collection_basis")) if f.key.endswith("2026-12-07.txt")
    )
    assert "수집일 기준" in coll.data.decode()


def test_long_clause_is_cut_with_head_sentence() -> None:
    plan = plan_for("insert_middle")
    v = plan.versions[0]
    clause = dict(v.clauses[0])
    clause["text"] = "가상의 머리 문장이다.\n" + "\n".join(
        "① " + "가" * 30 + "다." for _ in range(4)
    )
    files = C.clause_files(plan, v, clause, limit=40, head_max=200)
    texts = [f.data.decode() for f in files if f.key.endswith(".txt")]
    assert len(texts) > 1
    assert "#p1" in files[0].key
    assert texts[0].splitlines()[0].endswith("(1/" + str(len(texts)) + ")]")
    assert "[머리] 가상의 머리 문장이다." in texts[1]
    assert "[머리]" not in texts[0]


def test_estimate_and_cutting_rules() -> None:
    assert C.estimate_tokens("가나다") == 3
    assert C.estimate_tokens("abcde") == 2
    assert C.cut_pieces("", 10) == [""]
    one = "This is a single very long sentence without a stop" * 3
    assert C.cut_pieces(one, 5) == [one]  # a sentence over the limit stays whole
    assert len(C.cut_pieces("First one. Second one. Third one.", 4)) == 3
    table = "| h1 | h2 |\n| --- | --- |\n" + "\n".join("| r" + str(i) + " | v |" for i in range(6))
    parts = C.cut_pieces(table, 12)
    assert len(parts) > 1
    assert all(p.startswith("| h1 | h2 |\n| --- | --- |") for p in parts)
    assert C.head_sentence("x" * 300, 200).endswith("…")
    assert len(C.head_sentence("x" * 300, 200)) == 200


def test_table_grid_handles_spans() -> None:
    html = '<table><tr><th colspan="2">H</th></tr><tr><td>a</td><td>b</td></tr></table>'
    assert C.table_grid(html) == [["H", "H"], ["a", "b"]]
    assert C.table_markdown("<table></table>") == []
    assert C.body_text("x [표 2]", ["<table><tr><td>1</td></tr></table>"]) == "x [표 2]"


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"doc_id": ""}, "misses doc_id"),
        ({"extra": 1}, "unknown keys"),
        ({"valid_from": "20250101"}, "must be an integer"),
        ({"piece_no": True}, "must be an integer"),
        ({"doc_status": "invalid"}, "final or draft"),
        ({"codes": []}, "non-empty list"),
        ({"codes": "제1조"}, "non-empty list"),
        ({"codes": ["제1조", ""]}, "non-empty strings"),
        ({"dup_group": ""}, "dup_group"),
    ],
)
def test_check_sidecar_rejects(change: dict[str, Any], message: str) -> None:
    attrs = dict(sidecars("insert_middle")[0]["metadataAttributes"], **change)
    with pytest.raises(InvalidError, match=message):
        C.check_sidecar({"metadataAttributes": attrs})
    with pytest.raises(InvalidError, match="must be"):
        C.check_sidecar({"other": {}})


def test_write_files_is_idempotent_and_deletes_missing() -> None:
    store = FakeObjectStore()
    old = C.build_files(plan_for("reparse", 0))
    first = C.write_files(store, "KGT-REPARSE", old)
    assert (first.written_txt, first.written_meta, first.deleted) == (2, 2, 0)
    again = C.write_files(store, "KGT-REPARSE", old)
    assert (again.changed, again.unchanged) == (0, 4)
    new = C.build_files(plan_for("reparse", 1))
    third = C.write_files(store, "KGT-REPARSE", new)
    assert third.deleted == 2  # 제2조 files are gone, 제2조의2 is new
    assert sorted(store.list(C.doc_prefix("KGT-REPARSE"))) == sorted(f.key for f in new)
    kept = C.write_files(store, "KGT-REPARSE", new[:2], delete=False)
    assert kept.deleted == 0
    assert store.content_type(new[1].key) == "application/json"

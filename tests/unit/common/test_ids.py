"""rqa_common.ids against contracts/examples/ids.json (D-095) + invariant 4 (ID round trip)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import pytest

from rqa_common import ids
from rqa_common.errors import InvalidError

pytestmark = pytest.mark.py39

KINDS = (
    "source",
    "doc_id",
    "site_code",
    "version_id",
    "file_sha",
    "content_hash",
    "text_sha",
    "run_id",
    "parser_version",
    "clause_key",
    "clause_ver_id",
)


def test_vector_file_covers_every_kind(ids_vectors: Any) -> None:
    for kind in KINDS:
        assert len(ids_vectors[kind]["valid"]) >= 2, kind
        assert len(ids_vectors[kind]["invalid"]) >= 2, kind
    assert len(ids_vectors["roundtrip"]) >= 2


@pytest.mark.parametrize("kind", KINDS)
def test_valid_vectors_pass(ids_vectors: Any, kind: str) -> None:
    for value in ids_vectors[kind]["valid"]:
        assert ids.check(kind, value) == value
        assert ids.is_valid(kind, value)


@pytest.mark.parametrize("kind", KINDS)
def test_invalid_vectors_fail(ids_vectors: Any, kind: str) -> None:
    for value in ids_vectors[kind]["invalid"]:
        with pytest.raises(InvalidError):
            ids.check(kind, value)
        assert not ids.is_valid(kind, value), value


def test_roundtrip_vectors(ids_vectors: Any) -> None:
    for case in ids_vectors["roundtrip"]:
        key = ids.make_clause_key(case["source"], case["doc_id"], case["path"])
        assert key == case["clause_key"]
        cvid = ids.make_clause_ver_id(key, case["version_id"])
        assert cvid == case["clause_ver_id"]
        assert ids.split_clause_ver_id(cvid) == (key, case["version_id"])
        assert ids.split_clause_key(key) == (case["source"], case["doc_id"], tuple(case["path"]))
        assert ids.safe_name(cvid) == case["safe_name"]
        assert ids.unsafe_name(case["safe_name"]) == cvid


def test_unknown_kind_is_invalid() -> None:
    with pytest.raises(InvalidError):
        ids.check("node_id", "Agency:MFDS")


def test_check_version_id_rejects_non_string() -> None:
    with pytest.raises(InvalidError):
        ids.check_version_id(20240801)  # type: ignore[arg-type]


def test_make_clause_key_rejects_bad_parts() -> None:
    with pytest.raises(InvalidError):
        ids.make_clause_key("MFDS", "MFDS-GMP-REG", [])
    with pytest.raises(InvalidError):
        ids.make_clause_key("MFDS", "MFDS-GMP-REG", "제1조")  # a str is not a path
    with pytest.raises(InvalidError):
        ids.make_clause_key("MFDS", "MFDS_GMP", ["제1조"])
    with pytest.raises(InvalidError):
        ids.make_clause_key("MFDS", "MFDS-GMP-REG", ["ｱ"])  # half-width katakana


def test_split_clause_ver_id_splits_at_last_at() -> None:
    with pytest.raises(InvalidError):
        ids.split_clause_ver_id("MFDS/MFDS-GMP-REG/제1조")
    with pytest.raises(InvalidError):
        ids.split_clause_key(None)  # type: ignore[arg-type]


def test_text_sha_normalizes_and_includes_tables() -> None:
    base = ids.text_sha("가나다  라\r\n마바  \n")
    assert base == ids.text_sha("가나다 라\n마바")
    assert ids.TEXT_SHA_RE.match(base)
    with_table = ids.text_sha(
        "가나다 라\n마바", tables=['<table class="x"><tr><td>1</td></tr></table>']
    )
    assert with_table != base
    assert with_table == ids.text_sha(
        "가나다 라\n마바", tables=["<TABLE><tr><td>1</td></tr></table>"]
    )
    assert with_table != ids.text_sha(
        "가나다 라\n마바", tables=["<table><tr><td>2</td></tr></table>"]
    )


def test_file_sha() -> None:
    assert ids.file_sha(b"") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    assert ids.FILE_SHA_RE.match(ids.file_sha(bytearray(b"x")))
    with pytest.raises(InvalidError):
        ids.file_sha("text")  # type: ignore[arg-type]


def test_safe_name_rejects_bad_input() -> None:
    with pytest.raises(InvalidError):
        ids.safe_name("not an id")
    with pytest.raises(InvalidError):
        ids.unsafe_name("MFDS_MFDS-GMP-REG_제1조")


def test_ymd_int_and_back() -> None:
    assert ids.ymd_int("2026-03-01") == 20260301
    assert ids.ymd_int("2024-08-01.r2") == 20240801
    assert ids.ymd_int(date(2026, 3, 1)) == 20260301
    assert ids.ymd_int(datetime(2026, 3, 1, 12, 0)) == 20260301
    assert ids.ymd_int(None) is None
    assert ids.ymd_str(20260301) == "2026-03-01"
    assert ids.ymd_str(ids.VALID_TO_OPEN) == ids.VALID_TO_OPEN_STR
    assert ids.ymd_str(ids.VALID_FROM_UNKNOWN) == ids.VALID_FROM_UNKNOWN_STR


@pytest.mark.parametrize("bad", ["2026-02-30", "2026/03/01", "", "x"])
def test_ymd_int_rejects(bad: str) -> None:
    with pytest.raises(InvalidError):
        ids.ymd_int(bad)


@pytest.mark.parametrize("bad", [0, 20260230, 99991232, True])
def test_ymd_str_rejects(bad: int) -> None:
    with pytest.raises(InvalidError):
        ids.ymd_str(bad)


def test_sentinels() -> None:
    assert ids.CURRENT == ids.VALID_TO_OPEN == 99991231
    assert ids.VALID_FROM_UNKNOWN == 10000101
    assert ids.VALID_FROM_TIMELESS == 0

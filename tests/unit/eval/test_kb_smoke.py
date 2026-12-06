"""eval/kb_smoke.py on a fake KB and an in-memory curated/kb/ (07-parse-ingest-kb.md 12.2)."""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping
from datetime import timezone
from pathlib import Path
from typing import Any

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

from eval import kb_smoke as K
from rqa_common.adapters.fake import FakeObjectStore
from rqa_common.errors import ConfigError, InvalidError

RUN = "ingest-2026-12-07-2"
TODAY = 20261207


def _meta(**kw: Any) -> dict[str, Any]:
    base = {
        "agency": "MFDS",
        "doc_type": "regulation",
        "doc_id": "doc-a",
        "version": "2026-01-01",
        "valid_from": 20260101,
        "valid_to": K.OPEN_END,
        "doc_status": "final",
        "version_basis": "effective",
        "window_state": "open",
        "language": "ko",
        "clause_key": "a1",
        "clause_ver_id": "a1@2026-01-01",
        "piece_no": 1,
        "file_sha": "0" * 64,
        "trust": "api_official",
    }
    base.update(kw)
    return base


def _put(store: FakeObjectStore, key: str, body: str, head: str = "", **meta: Any) -> None:
    lines = ["[MFDS | 가짜 규정 | 2026-01-01 시행 | 제1조]"]
    if head:
        lines.append("[머리] " + head)
    lines.append(body)
    store.put(key, ("\n".join(lines) + "\n").encode("utf-8"))
    store.put(key + ".metadata.json", json.dumps({"metadataAttributes": _meta(**meta)}).encode())


def _world() -> FakeObjectStore:
    store = FakeObjectStore()
    _put(store, "curated/kb/doc-a/a1.txt", "가 조항 본문 하나", doc_id="doc-a")
    _put(
        store,
        "curated/kb/doc-a/a2.txt",
        "가 조항 본문 둘",
        head="머리 문장",
        clause_key="a2",
        clause_ver_id="a2@2026-01-01",
    )
    # old version of doc-a (closed at 20260101)
    _put(
        store,
        "curated/kb/doc-a/a1-old.txt",
        "가 조항 옛 본문",
        version="2025-01-01",
        clause_ver_id="a1@2025-01-01",
        valid_from=20250101,
        valid_to=20260101,
        window_state="closed",
    )
    _put(
        store,
        "curated/kb/doc-f/f1.txt",
        "fda clause text one",
        agency="FDA",
        doc_id="doc-f",
        clause_key="f1",
        clause_ver_id="f1@2026-03-01",
        version="2026-03-01",
        valid_from=20260301,
        language="en",
    )
    summary = {"loaded": [{"doc_id": "doc-a", "version_id": "2026-01-01"}]}
    store.put("staging/load/run_id=" + RUN + "/summary.json", json.dumps(summary).encode())
    return store


class FakeKb:
    """Filters on sidecar values; the piece whose body starts with the query ranks first."""

    def __init__(self, pieces: list[K.Piece], *, ignore_filter: bool = False) -> None:
        self.pieces = pieces
        self.ignore_filter = ignore_filter
        self.job: Mapping[str, Any] | None = {
            "status": "COMPLETE",
            "statistics": {"numberOfDocumentsFailed": 0},
        }
        self.calls: list[Mapping[str, Any]] = []

    @staticmethod
    def _meta(p: K.Piece) -> dict[str, Any]:
        return {
            "agency": p.agency,
            "doc_id": p.doc_id,
            "valid_from": float(p.valid_from),  # Retrieve gives numbers back as floats
            "valid_to": float(p.valid_to),
            "doc_status": p.doc_status,
            "clause_ver_id": p.clause_ver_id,
        }

    def _match(self, meta: Mapping[str, Any], flt: Mapping[str, Any]) -> bool:
        for part in flt["andAll"]:
            ((op, arg),) = part.items()
            value = meta[arg["key"]]
            if op == "equals" and value != arg["value"]:
                return False
            if op == "lessThanOrEquals" and not value <= arg["value"]:
                return False
            if op == "greaterThan" and not value > arg["value"]:
                return False
        return True

    def retrieve(self, text: str, flt: Mapping[str, Any], n: int) -> list[K.Hit]:
        self.calls.append(flt)
        found = [p for p in self.pieces if self.ignore_filter or self._match(self._meta(p), flt)]
        found.sort(key=lambda p: (not p.body.startswith(text), p.key))
        return [K.Hit(p.clause_ver_id, "[h]\n" + p.body, self._meta(p)) for p in found[:n]]

    def latest_ingestion(self) -> Mapping[str, Any] | None:
        return self.job


QUERIES = {"MFDS": "가 조항", "FDA": "fda clause"}


def _run(store: FakeObjectStore, kb: FakeKb, **kw: Any) -> K.Report:
    args: dict[str, Any] = {
        "store": store,
        "kb": kb,
        "today": TODAY,
        "sample_n": 20,
        "self_top1_min": 19,
        "queries": QUERIES,
    }
    args.update(kw)
    return K.run(RUN, **args)


def test_all_checks_pass_on_a_clean_kb() -> None:
    store = _world()
    kb = FakeKb(K.read_pieces(store))
    report = _run(store, kb, embed=lambda text: 2 * K.estimate_tokens(text))
    assert report.ok, K.format_report(report)
    assert [c.no for c in report.checks] == [1, 2, 3, 4, 5, 6]
    assert report.checks[1].detail.startswith("3/3 first")
    assert report.token_ratio == pytest.approx(2.0)
    assert "kb_smoke: OK" in K.format_report(report)
    assert report.as_dict()["ok"] is True


def test_read_pieces_strips_header_and_head_line() -> None:
    pieces = {p.clause_ver_id: p for p in K.read_pieces(_world())}
    assert pieces["a2@2026-01-01"].body == "가 조항 본문 둘"
    assert pieces["a1@2025-01-01"].current is False
    assert pieces["f1@2026-03-01"].agency == "FDA"


def test_sidecar_missing_is_an_error() -> None:
    store = _world()
    store.delete("curated/kb/doc-a/a1.txt.metadata.json")
    with pytest.raises(InvalidError, match="sidecar missing"):
        K.read_pieces(store)


def test_sample_is_stratified_and_reproducible() -> None:
    pieces = [
        K.Piece(
            "k" + a + str(i), a + str(i) + "@2026-01-01", "d", a, "v", 1, K.OPEN_END, "final", "b"
        )
        for a in ("EMA", "FDA", "MFDS")
        for i in range(10)
    ]
    first = K.sample(pieces, 6, RUN)
    assert first == K.sample(pieces, 6, RUN)
    assert sorted(p.agency for p in first) == ["EMA", "EMA", "FDA", "FDA", "MFDS", "MFDS"]
    assert K.sample(pieces, 6, RUN + "x") != first
    assert len(K.sample(pieces[:2], 6, RUN)) == 2


def test_filter_leak_fails_checks_4_and_6() -> None:
    store = _world()
    report = _run(store, FakeKb(K.read_pieces(store), ignore_filter=True))
    failed = {c.no for c in report.checks if not c.ok}
    assert {4, 5, 6} <= failed
    assert "a1@2025-01-01" in report.checks[3].failures
    assert "kb_smoke: FAILED" in K.format_report(report)


def test_failed_ingestion_and_missing_job() -> None:
    store = _world()
    kb = FakeKb(K.read_pieces(store))
    kb.job = {"status": "COMPLETE", "statistics": {"numberOfDocumentsFailed": 2}}
    assert not K.check_failed_docs(kb).ok
    kb.job = None
    assert K.check_failed_docs(kb).detail == "no ingestion job"


def test_agency_without_query_or_hits() -> None:
    store = _world()
    pieces = K.read_pieces(store)
    check = K.check_agencies(FakeKb(pieces), pieces, {"MFDS": "가"}, TODAY)
    assert not check.ok
    assert check.failures == ["FDA: no query in eval/smoke_queries.yaml"]
    check = K.check_agencies(FakeKb([]), pieces, QUERIES, TODAY)
    assert check.failures == ["FDA: no hit", "MFDS: no hit"]


def test_self_retrieval_counts_same_text_as_first() -> None:
    p = K.Piece("k1", "x@2026-01-01", "d", "MFDS", "v", 1, K.OPEN_END, "final", "같은 본문")
    twin = K.Piece("k0", "y@2026-01-01", "d", "MFDS", "v", 1, K.OPEN_END, "final", "같은 본문")
    assert K.check_self(FakeKb([twin, p]), [p], 1, TODAY).ok
    other = K.Piece("k0", "z@2026-01-01", "d", "MFDS", "v", 1, K.OPEN_END, "final", "다른 것")
    check = K.check_self(FakeKb([other]), [p], 1, TODAY)
    assert not check.ok
    assert check.failures == ["x@2026-01-01 -> z@2026-01-01"]


def test_empty_curated_fails_self_check() -> None:
    store = FakeObjectStore()
    store.put("staging/load/run_id=" + RUN + "/summary.json", b"{}")
    report = _run(store, FakeKb([]))
    assert not report.checks[1].ok
    assert "no current final piece" in report.checks[1].detail


def test_hit_without_window_values_is_an_error() -> None:
    with pytest.raises(InvalidError, match="valid_from"):
        K.outside(K.Hit("x", "t", {"valid_to": 1}), TODAY)


def test_bad_run_id_and_as_of() -> None:
    with pytest.raises(InvalidError):
        K.run(
            "bad run id",
            store=_world(),
            kb=FakeKb([]),
            today=TODAY,
            sample_n=1,
            self_top1_min=1,
            queries={},
        )
    assert K.parse_as_of("20260101") == 20260101
    for bad in ("2026-01-01", "20261340", "29990101"):
        with pytest.raises(InvalidError):
            K.parse_as_of(bad)


def test_queries_file(tmp_path: Path) -> None:
    queries = K.load_queries()
    assert {"LAW", "MFDS", "FDA", "EMA", "ICH", "WHO", "EC"} <= set(queries)
    bad = tmp_path / "q.yaml"
    bad.write_text("queries:\n  MFDS: ''\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        K.load_queries(bad)


def test_today_int_uses_seoul_date() -> None:
    from datetime import datetime

    late_utc = datetime(2026, 12, 6, 20, 0, tzinfo=timezone.utc).astimezone(K.TZ)  # noqa: UP017
    assert K.today_int(late_utc) == 20261207

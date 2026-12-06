"""glue/notice.py: the revision notice of one load run (07 17.3, 13 11) + EV-14 format check."""

from __future__ import annotations

from typing import Any

from eval import notice_format as F
from glue import notice as N
from rqa_common.adapters.fake import FakeRegistry
from tests.unit.glue.memsql import MemSql

RUN = "ingest-2026-12-10"
PK = "DOC#MFDS#KGT-A"


def _revision(sk: str, status: str = "REVISED", **extra: Any) -> dict[str, Any]:
    return {
        "doc_id": "KGT-A",
        "source": "MFDS",
        "registry_sk": sk,
        "version_id": "2026-01-01",
        "from_ver": "2025-01-01",
        "status": status,
        "revision_counts": {"substantive": 2, "editorial": 1},
        **extra,
    }


def _build(**kw: Any) -> tuple[Any, Any]:
    sql = kw.pop("sql", None) or MemSql()
    args: dict[str, Any] = {
        "run_id": RUN,
        "trigger": "schedule",
        "revisions": [_revision("VER#2026-01-01#c")],
        "loaded": [{"pk": PK, "sk": "VER#2026-01-01#c"}, {"pk": "DOC#FDA#KGT-B", "sk": "VER#b"}],
        "review_kinds": {"change_low_conf": 2, "guardrails": 1},
        "registry": FakeRegistry(),
        "sql": sql,
    }
    args.update(kw)
    return N.build(**args)


def test_notice_for_a_substantive_change_follows_the_mail_format() -> None:
    sql = MemSql()
    sql.changes = [
        {"clause_key": "MFDS/KGT-A/제3조", "change_type": "modified", "summary": "기한을 30일로"},
        {"clause_key": "MFDS/KGT-A/제9조", "change_type": "added", "summary": None},
    ]
    notice, skipped = _build(sql=sql)
    assert skipped is None
    assert notice["targets"] == [{"pk": PK, "sk": "VER#2026-01-01#c"}]
    assert notice["counts"] == {"revised": 1, "review": 3, "list": 1}
    msg = notice["message"]
    assert msg.splitlines()[0] == "RQA ingest-2026-12-10 | 개정 1 · 검토 3 · 목록 1"
    assert "- KGT-A 2025-01-01 -> 2026-01-01 (실질 2)" in msg
    assert "  · MFDS/KGT-A/제3조 modified: 기한을 30일로" in msg
    assert "- KGT-B VER#b" in msg
    assert notice["subject"] == "[rqa] revision 1 - ingest-2026-12-10"
    assert F.check(notice["subject"], msg) == []


def test_no_notice_without_a_substantive_change_or_on_quiet_triggers() -> None:
    assert _build(revisions=[_revision("VER#x", "EDITORIAL")]) == (None, "no_substantive_change")
    assert _build(revisions=[]) == (None, "no_substantive_change")
    assert _build(trigger="backfill") == (None, "trigger_backfill")
    assert _build(trigger="reprocess") == (None, "trigger_reprocess")


def test_a_version_notified_before_is_not_sent_again() -> None:
    registry = FakeRegistry()
    registry.put({"PK": PK, "SK": "VER#2026-01-01#c", "notified_at": "2026-12-09T01:00:00Z"})
    assert _build(registry=registry) == (None, "no_substantive_change")


def test_long_body_is_cut_with_a_closing_line() -> None:
    sql = MemSql()
    sql.changes = [
        {
            "clause_key": "MFDS/KGT-A/제" + str(i) + "조",
            "change_type": "modified",
            "summary": "가" * 300,
        }
        for i in range(40)
    ]
    notice, _ = _build(sql=sql, limits=N.NoticeLimits(body_max_chars=1500, summary_max_chars=50))
    msg = notice["message"]
    assert len(msg) <= 1500
    assert "… (생략 " in msg
    assert F.check(notice["subject"], msg, 1500) == []  # every section stays


def test_cut_and_clean_helpers() -> None:
    assert N.cut(["a", "b"], 100) == "a\nb"
    assert N.cut(["head", "x" * 50, "y"], 40) == "head\n… (생략 2줄)"
    assert N.cut(["head", "tail"], 9) == "head\ntail"  # the last line needs no room for a mark
    assert N._clean(" x \n y ", 10) == "x y"
    assert N._clean("abcdef", 4) == "abc…"
    assert len(N.subject("ingest-" + "9" * 200, 3)) == N.SUBJECT_MAX

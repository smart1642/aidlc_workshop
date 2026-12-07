"""EV-14 (12-eval.md 12, 13 11): the revision notice mail format check."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from eval import notice_format as F

GOOD = "\n".join(
    [
        "RQA ingest-2026-12-10 | 개정 1 · 검토 0 · 목록 2",
        "",
        "[개정]",
        "- KGT-A 2025-01-01 -> 2026-01-01 (실질 1)",
        "",
        "[검토 필요]",
        "- 없음",
        "",
        "[목록 갱신]",
        "- KGT-B VER#b",
    ]
)


def test_a_good_mail_passes() -> None:
    assert F.check("[rqa] revision 1 - ingest-2026-12-10", GOOD) == []


@pytest.mark.parametrize(
    ("subject", "message", "problem"),
    [
        ("개정 알림", GOOD, "subject must start with ASCII"),
        ("[rqa] 개정", GOOD, "subject must be printable ASCII"),
        ("x" * 101, GOOD, "subject longer than 100"),
        (
            "[rqa] r",
            "개정 1 · 검토 0 · 목록 0\n[개정]\n[검토 필요]\n[목록 갱신]",
            "first line must start",
        ),
        ("[rqa] r", GOOD.replace("개정 1 ·", "개정 0 ·"), "a notice needs 개정 1 or more"),
        ("[rqa] r", GOOD.replace(" | 개정 1 · 검토 0 · 목록 2", ""), "first line has no head"),
        ("[rqa] r", GOOD.replace("[검토 필요]", "[검토]"), "sections must be"),
        ("[rqa] r", GOOD + "\x07", "control characters"),
    ],
)
def test_each_rule(subject: str, message: str, problem: str) -> None:
    assert any(p.startswith(problem) for p in F.check(subject, message)), F.check(subject, message)


def test_sections_out_of_order_and_too_long() -> None:
    swapped = (
        GOOD.replace("[개정]", "[TMP]")
        .replace("[목록 갱신]", "[개정]")
        .replace("[TMP]", "[목록 갱신]")
    )
    assert any(p.startswith("sections must be") for p in F.check("[rqa] r", swapped))
    assert "body longer than 50" in F.check("[rqa] r", GOOD, max_chars=50)


def test_main_reads_a_notice_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"subject": "[rqa] r", "message": GOOD}), encoding="utf-8")
    assert F.main([str(good)]) == 0
    assert capsys.readouterr().out.strip() == "ok"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"subject": "", "message": "x"}), encoding="utf-8")
    assert F.main([str(bad)]) == 1
    assert F.main([]) == 2

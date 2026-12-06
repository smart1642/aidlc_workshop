"""docs/worklog.md: entry heading and the four fields in order (13-infra-security-ops.md 11)."""

from __future__ import annotations

import re

import pytest

from tests.unit.helpers import REPO_ROOT

HEADING_RE = re.compile(r"^## \d{4}-\d{2}-\d{2} \d{2}:\d{2} · S\d$")
FIELDS = ("배경", "작업", "결과", "후속")
RECORDS = "## 기록"
EXPERIMENTS = "## 실험"


def entry_problems(text: str) -> list[str]:
    """Problems in the part after `## 기록` (up to `## 실험`, if any)."""
    if RECORDS not in text:
        return ["no `## 기록` section"]
    body = text.split(RECORDS, 1)[1].split("\n" + EXPERIMENTS, 1)[0]
    problems: list[str] = []
    entries = re.split(r"\n(?=## )", "\n" + body.strip("\n"))
    for chunk in entries[1:]:
        lines = [ln for ln in chunk.strip("\n").splitlines() if ln.strip()]
        head = lines[0]
        if not HEADING_RE.match(head):
            problems.append("bad heading: " + head)
            continue
        labels = [ln[2:].split(":", 1)[0] for ln in lines[1:] if ln.startswith("- ")]
        if tuple(labels[:4]) != FIELDS:
            problems.append(head + ": fields must be " + " · ".join(FIELDS))
    return problems


def test_repo_worklog_is_well_formed() -> None:
    text = (REPO_ROOT / "docs/worklog.md").read_text(encoding="utf-8")
    assert text.startswith("# 작업 로그\n")
    assert entry_problems(text) == []


def test_good_entries_pass() -> None:
    text = (
        "# 작업 로그\n\n## 기록\n\n"
        "## 2026-12-01 10:00 · S4\n- 배경: a\n- 작업: b\n- 결과: c 3건\n- 후속: 없음\n\n"
        "## 2026-12-02 09:30 · S5\n- 배경: a\n- 작업: b\n- 결과: c\n- 후속: d\n\n"
        "## 실험\n\n| 실행일 | ID |\n"
    )
    assert entry_problems(text) == []


@pytest.mark.parametrize(
    "entry",
    [
        "## 2026-12-01 · S4\n- 배경: a\n- 작업: b\n- 결과: c\n- 후속: d\n",
        "## 2026-12-01 10:00 · S4\n- 배경: a\n- 결과: c\n- 작업: b\n- 후속: d\n",
        "## 2026-12-01 10:00 · P4\n- 배경: a\n- 작업: b\n- 결과: c\n- 후속: d\n",
    ],
)
def test_bad_entries_fail(entry: str) -> None:
    assert entry_problems("# 작업 로그\n\n## 기록\n\n" + entry) != []


def test_missing_records_section_fails() -> None:
    assert entry_problems("# 작업 로그\n") == ["no `## 기록` section"]

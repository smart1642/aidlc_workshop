"""EV-14: format check of a revision notice mail (12-eval.md 12, 13-infra-security-ops.md 11, Q09).

`check(subject, message)` returns the problems (empty = the mail follows the format):

- subject: not empty, starts with an ASCII letter / digit / `[`, printable ASCII only, at most
  100 characters (the SNS email subject limit)
- first line of the body starts with ASCII and holds the head `개정 N · 검토 N · 목록 N`
- 개정 N is at least 1 (a notice goes out only for a substantive change)
- the sections come in the order 개정 -> 검토 필요 -> 목록 갱신 (each once)
- the body is at most `max_chars` characters and has no control characters but newlines

The load-fingerprint comparison of the received EV-14 is R03 (D-102).

Usage: python -m eval.notice_format <notice.json>   (a summary.json `notice` object)
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path

HEAD_RE = re.compile(r"개정 (\d+) · 검토 (\d+) · 목록 (\d+)")
SECTIONS = ("[개정]", "[검토 필요]", "[목록 갱신]")
SUBJECT_MAX = 100
DEFAULT_MAX_CHARS = 6000
_ASCII_START = re.compile(r"^[A-Za-z0-9\[]")


def _printable_ascii(text: str) -> bool:
    return all(32 <= ord(ch) < 127 for ch in text)


def check(subject: str, message: str, max_chars: int = DEFAULT_MAX_CHARS) -> list[str]:
    problems: list[str] = []
    if not subject or not _ASCII_START.match(subject):
        problems.append("subject must start with ASCII")
    elif not _printable_ascii(subject):
        problems.append("subject must be printable ASCII")
    if len(subject) > SUBJECT_MAX:
        problems.append("subject longer than " + str(SUBJECT_MAX))
    lines = message.split("\n")
    first = lines[0] if lines else ""
    if not _ASCII_START.match(first):
        problems.append("first line must start with ASCII")
    head = HEAD_RE.search(first)
    if head is None:
        problems.append("first line has no head 개정 N · 검토 N · 목록 N")
    elif int(head.group(1)) < 1:
        problems.append("a notice needs 개정 1 or more")
    found = [line.strip() for line in lines if line.strip() in SECTIONS]
    if found != list(SECTIONS):
        problems.append("sections must be " + " -> ".join(SECTIONS) + ", got " + str(found))
    if len(message) > max_chars:
        problems.append("body longer than " + str(max_chars))
    if any(ord(ch) < 32 and ch != "\n" for ch in message):
        problems.append("control characters in the body")
    return problems


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: python -m eval.notice_format <notice.json>", file=sys.stderr)
        return 2
    data = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    problems = check(str(data.get("subject") or ""), str(data.get("message") or ""))
    for p in problems:
        print(p)
    print("ok" if not problems else str(len(problems)) + " problem(s)")
    return 0 if not problems else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

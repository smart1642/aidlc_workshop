"""Shared pieces of the split methods (07-parse-ingest-kb.md 4 · 4.1 · 4.3).

A method turns blocks into `Draft`s (scope + number + section_path + body). `finish()` builds
the keys, flags 삭제 articles and duplicate / invalid keys; the pipeline adds version fields.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from ..rules import MethodRules, Rules
from .keys import key_error, normalize_segment

SENTENCE_END_RE = re.compile(r"[.。!?;:]\s*$|다\.?$|요\.?$")


@dataclass
class SplitContext:
    source: str
    doc_id: str
    title: str | None
    labelled: bool = False  # api_xml: boundaries only from structured blocks
    # The version's own promulgation (number, ISO date) for 부칙 (07 4.1); None = unknown.
    promulgation_no: str | None = None
    published_at: str | None = None
    effective_at: str | None = None


@dataclass
class Draft:
    scope: tuple[str, ...]
    num: str | None
    section_path: list[str]
    number: str | None = None
    lines: list[str] = field(default_factory=list)
    tables: list[str] = field(default_factory=list)
    pages: list[int] = field(default_factory=list)
    block_ids: list[str] = field(default_factory=list)
    title_words: list[str] = field(default_factory=list)  # context headings kept in the path only
    head_line: bool = False  # the first line is the label / heading line
    effective_override: str | None = None
    key: str | None = None
    is_deleted: bool = False
    depth: int = 0
    children: int = 0
    heading_stripped: bool = False

    def add(self, block: dict[str, Any], placeholder: str) -> None:
        if block["type"] == "table" and block.get("table"):
            self.tables.append(block["table"])
            self.lines.append(placeholder.format(n=len(self.tables)))
        else:
            self.lines.append(block["text"])
        page = int(block.get("page") or 1)
        if page not in self.pages:
            self.pages.append(page)
        self.block_ids.append(block["block_id"])

    @property
    def text(self) -> str:
        return "\n".join(self.lines)

    def segments(self) -> list[str]:
        return [*self.scope, *([self.num] if self.num is not None else [])]


@dataclass
class SplitResult:
    method: str
    drafts: list[Draft]
    key_stability: str
    known_block_ids: list[str] = field(default_factory=list)  # old 부칙 etc. (coverage.known)
    skipped: int = 0
    duplicated: int = 0
    invalid_keys: list[str] = field(default_factory=list)
    problems: list[tuple[str, str]] = field(default_factory=list)  # (review kind, reason)


def match_label(text: str, patterns: Sequence[re.Pattern[str]]) -> str | None:
    for p in patterns:
        m = p.match(text)
        if m:
            return m.group("label")
    return None


def matches(text: str, patterns: Sequence[re.Pattern[str]]) -> bool:
    return any(p.search(text) for p in patterns)


def is_title_line(block: dict[str, Any]) -> bool:
    """A heading, or one short line without a sentence end (07 4.2 "제목 한 줄")."""
    text = block["text"]
    if block["type"] == "heading":
        return True
    return "\n" not in text and len(text) <= 80 and not SENTENCE_END_RE.search(text)


def strip_heading(draft: Draft) -> None:
    """The heading that went to section_path leaves the body (07 4.1 조항 제목); its words stay
    countable through title_words. A clause that is only its heading keeps it as text."""
    if not draft.head_line or not draft.lines or not draft.section_path:
        return
    head, first = draft.section_path[-1], draft.lines[0]
    if not first.startswith(head):
        return
    rest = first[len(head) :].strip()
    lines = ([rest] if rest else []) + draft.lines[1:]
    if not "".join(lines).strip():
        return
    draft.title_words.append(head)
    draft.lines = lines
    draft.head_line = False
    draft.heading_stripped = True


def body_after_label(draft: Draft, label: str | None) -> str:
    """The body without its label (for the 삭제 check)."""
    if draft.heading_stripped:
        return draft.text.strip()
    if draft.head_line:
        return "\n".join(draft.lines[1:]).strip()
    text = draft.text.strip()
    if label and text.startswith(label):
        text = text[len(label) :]
    return re.sub(r"^\s*(\([^)]*\))?\s*", "", text)


def finish(
    drafts: list[Draft],
    ctx: SplitContext,
    rules: Rules,
    method: MethodRules,
    result: SplitResult,
) -> SplitResult:
    """Keys (rules 1-6), 삭제 flags, duplicates and invalid keys."""
    seen: set[str] = set()
    for d in drafts:
        segments = [normalize_segment(s, rules) for s in d.segments()]
        error = key_error(ctx.source, ctx.doc_id, segments)
        key = ctx.source + "/" + ctx.doc_id + "/" + "/".join(segments)
        if error:
            result.invalid_keys.append(key)
        elif key in seen:
            result.duplicated += 1
        seen.add(key)
        d.key = key
        strip_heading(d)
        if rules.deleted is not None:
            d.is_deleted = bool(rules.deleted.match(body_after_label(d, d.number)))
    result.drafts = drafts
    result.key_stability = method.key_stability
    return result

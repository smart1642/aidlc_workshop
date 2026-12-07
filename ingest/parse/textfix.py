"""Block text rules before the split (07-parse-ingest-kb.md 14, Q06 · PI-17).

- cleanup: `clause_rules.yaml` `cleanup.replace` in order (자리표시 ○○ · △△ -> `[값]`, checked
  boxes, 기입란), then a line with two or more □ / ☐ gets `[ ]` for each box (one □ is a bullet).
- hyphen: a word broken by a line-end hyphen (`manufac-` + `turing`) is joined when the joined
  word appears on its own elsewhere in the same document; otherwise the text stays as it was.
- foreign: text blocks whose letters are mostly outside Hangul / Latin (`foreign_ratio_min`) are
  translation blocks: left out of the clauses, their words counted in `coverage.known`.
- compared: 신구조문 대비표 = from a title line matching `compared_table.name_pattern` to the next
  scope marker (or the end), when that region has `min_lines` article lines (`제N조(`) and as many
  `-` / `+` lines. Left out of the clauses and the KB, marked in `report.compared_table`.

Tables are not rewritten (their HTML is the clause's table as is).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from .blocks import strip_tags
from .rules import MethodRules, Rules

TEXT_TYPES = frozenset({"heading", "paragraph", "list_item", "caption"})
BOXES = "□☐"
_HYPHEN_RE = re.compile(r"([A-Za-z]{2,})-(\n| )([a-z]{2,})")
_WORD_RE = re.compile(r"[A-Za-z]+")


def _boxes(line: str) -> str:
    if sum(line.count(b) for b in BOXES) < 2:
        return line
    return re.sub("[" + BOXES + r"]\s*", "[ ] ", line).rstrip()


def cleanup_text(text: str, rules: Rules) -> str:
    for pattern, repl in rules.cleanup:
        text = pattern.sub(repl, text)
    return "\n".join(_boxes(line) for line in text.split("\n"))


def cleanup_blocks(blocks: Iterable[dict[str, Any]], rules: Rules) -> int:
    """Apply the small rules in place; returns the number of changed blocks."""
    changed = 0
    for b in blocks:
        if b["type"] not in TEXT_TYPES:
            continue
        new = cleanup_text(b["text"], rules)
        if new != b["text"]:
            b["text"] = new
            changed += 1
    return changed


def _vocabulary(blocks: Sequence[dict[str, Any]]) -> set[str]:
    words: set[str] = set()
    for b in blocks:
        text = strip_tags(b["table"]) if b["type"] == "table" and b.get("table") else b["text"]
        for token in text.split():
            if token.endswith("-"):
                continue
            words.update(w.lower() for w in _WORD_RE.findall(token))
    return words


def dehyphenate(blocks: Sequence[dict[str, Any]]) -> int:
    """Join line-end hyphenated words seen whole elsewhere in the document (in place)."""
    vocab = _vocabulary(blocks)
    changed = 0

    def join(m: re.Match[str]) -> str:
        whole = m.group(1) + m.group(3)
        return whole if whole.lower() in vocab else m.group(0)

    for b in blocks:
        if b["type"] not in TEXT_TYPES:
            continue
        new = _HYPHEN_RE.sub(join, b["text"])
        if new != b["text"]:
            b["text"] = new
            changed += 1
    return changed


def _script(ch: str) -> str | None:
    """`own` for Hangul / Latin letters, `other` for other letters, None for the rest."""
    if not ch.isalpha():
        return None
    name = unicodedata.name(ch, "")
    if name.startswith(("HANGUL", "LATIN")):
        return "own"
    if name.startswith(("CJK UNIFIED", "CJK COMPATIBILITY IDEOGRAPH")):
        return None  # 한자 병기 in Korean text is neither
    return "other"


def is_foreign(text: str, ratio_min: float, min_chars: int) -> bool:
    kinds = [k for k in (_script(ch) for ch in text) if k is not None]
    if len(kinds) < min_chars:
        return False
    return kinds.count("other") / len(kinds) >= ratio_min


def foreign_blocks(blocks: Iterable[dict[str, Any]], rules: Rules) -> list[str]:
    if rules.foreign_ratio_min is None:
        return []
    return [
        b["block_id"]
        for b in blocks
        if b["type"] in TEXT_TYPES
        and is_foreign(b["text"], rules.foreign_ratio_min, rules.foreign_min_chars)
    ]


@dataclass
class ComparedTable:
    block_ids: list[str] = field(default_factory=list)
    article_lines: int = 0
    diff_lines: int = 0
    named: bool = False

    @property
    def found(self) -> bool:
        return bool(self.block_ids)

    def report(self) -> dict[str, Any] | None:
        if not self.named:
            return None
        return {
            "found": self.found,
            "blocks": len(self.block_ids),
            "article_lines": self.article_lines,
            "diff_lines": self.diff_lines,
        }


def _lines(block: dict[str, Any]) -> list[str]:
    """Text lines (a table block's text is its rows, cells joined by ` | `)."""
    return [ln.strip() for ln in str(block["text"]).split("\n")]


def compared_table(
    blocks: Sequence[dict[str, Any]], rules: Rules, method: MethodRules
) -> ComparedTable:
    """The 신구조문 대비표 region of the document, if the three conditions hold."""
    cmp = rules.compared
    out = ComparedTable()
    if cmp is None:
        return out
    start = next(
        (
            i
            for i, b in enumerate(blocks)
            if b["type"] != "header_footer" and cmp.name.search(b["text"])
        ),
        None,
    )
    if start is None:
        return out
    out.named = True
    region = [blocks[start]]
    for b in blocks[start + 1 :]:
        if b["type"] != "table" and any(mk.pattern.match(b["text"]) for mk in method.scope_markers):
            break
        region.append(b)
    lines = [ln for b in region if b["type"] != "header_footer" for ln in _lines(b)]
    articles = sum(1 for ln in lines if cmp.article_line.search(ln))
    diffs = sum(1 for ln in lines if cmp.diff_line.search(ln))
    out.article_lines, out.diff_lines = articles, diffs
    if articles >= cmp.min_lines and diffs >= cmp.min_lines:
        out.block_ids = [b["block_id"] for b in region]
    return out

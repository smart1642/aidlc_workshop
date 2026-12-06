"""Method `numbered`: numbered paragraphs up to `max_depth` (07-parse-ingest-kb.md 4.1 · 4.2).

WHO, EMA, ICH and Korean board files. Number styles come from clause_rules.yaml: dotted numbers
(`5.21`, depth = number of tokens) and the Korean order `1.` > `가.` > `1)` > `가)`.

- Only the chain of "next numbers" makes boundaries (4.1 번호절 경계): a label is accepted when
  it is the next sibling (gaps up to `max_skip`, counted in numbering.skipped), the first child
  of the current number, or the next number of an ancestor. "2 hours", dates and numbers after
  a stop heading (References) stay in the body. A scope marker (Annex, Appendix, Part, 별표)
  restarts the chain.
- Deeper labels than `max_depth` stay in their parent's body. An inner number that is only a
  title line goes to section_path; one with its own sentences is a clause of its own (body
  without its children).
- Within a scope, text before the first number is merged into `0`; headings outside the chain
  (`unnumbered_headings`: Glossary, References, 용어 ...) are `h.{k}` in order of appearance.
- Key number = the path tokens joined by `.` (`3.가.1)`, `5.21`, `Annex2/1.3`).

Method `outline` (Q06, FDA guidance `I. > A. > 1.`) is the same chain with its own styles
(roman, capital, digits); `split_outline` runs it. When a line matches several styles (`I.` is
roman and capital), the first style the chain accepts wins.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..rules import MethodRules, Rules, Style
from .common import (
    Draft,
    SplitContext,
    SplitResult,
    finish,
    is_title_line,
    matches,
)

METHOD = "numbered"


@dataclass
class Level:
    depth: int
    token: str
    sequence: str
    draft: Draft | None


@dataclass(frozen=True)
class Label:
    raw: str
    tokens: tuple[str, ...]  # absolute tokens for dotted labels, one token otherwise
    depth: int
    sequence: str
    dotted: bool


def parse_labels(text: str, styles: tuple[Style, ...]) -> list[Label]:
    """Every style match of the line, in style order."""
    out = []
    for s in styles:
        found = s.pattern.match(text)
        if not found:
            continue
        raw = found.group("label")
        if s.depth is None:
            tokens = tuple(raw.rstrip(".").split("."))
            out.append(Label(raw, tokens, len(tokens), s.sequence, True))
            continue
        token = raw[:-1] if raw.endswith(".") else raw
        out.append(Label(raw, (token,), s.depth, s.sequence, False))
    return out


def parse_label(text: str, styles: tuple[Style, ...]) -> Label | None:
    labels = parse_labels(text, styles)
    return labels[0] if labels else None


ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def roman_value(token: str) -> int | None:
    """`IV` -> 4; None for anything that is not a canonical roman numeral up to 399."""
    if not token or any(ch not in ROMAN for ch in token):
        return None
    total = 0
    for i, ch in enumerate(token):
        v = ROMAN[ch]
        total += -v if i + 1 < len(token) and ROMAN[token[i + 1]] > v else v
    return total if 0 < total < 400 and to_roman(total) == token else None


def to_roman(n: int) -> str:
    out = ""
    for value, sym in ((100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX")):
        while n >= value:
            out, n = out + sym, n - value
    return out + ("", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX")[n]


def _value(token: str, sequence: str, rules: Rules) -> int | None:
    base = token.strip("()")
    if sequence == "digits":
        return int(base) if base.isdigit() else None
    if sequence == "roman":
        return roman_value(base)
    letters = rules.sequences.get(sequence, "")
    i = letters.find(base)
    return i + 1 if base and i >= 0 else None


class Chain:
    """The current numbering chain of one scope."""

    def __init__(self, method: MethodRules, rules: Rules) -> None:
        self.method = method
        self.rules = rules
        self.levels: list[Level] = []

    def path(self) -> list[str]:
        return [lv.token for lv in self.levels]

    def accept(self, label: Label) -> int | None:
        """Number of skipped numbers if the label continues the chain, else None."""
        last = label.tokens[-1]
        value = _value(last, label.sequence, self.rules)
        if value is None:
            return None
        if label.dotted:
            parents = list(label.tokens[:-1])
            if len(self.levels) >= label.depth and self.path()[: label.depth - 1] == parents:
                same = self.levels[label.depth - 1]
                prev = _value(same.token, same.sequence, self.rules)
                gap = None if prev is None else value - prev - 1
                return gap if gap is not None and 0 <= gap <= self.method.max_skip else None
            if not self.levels or self.path() == parents:
                return value - 1 if value - 1 <= self.method.max_skip else None
            return None
        depth = label.depth
        if len(self.levels) >= depth:
            same = self.levels[depth - 1]
            prev = _value(same.token, same.sequence, self.rules)
            if same.sequence != label.sequence or prev is None:
                return None
            gap = value - prev - 1
            return gap if 0 <= gap <= self.method.max_skip else None
        if len(self.levels) == depth - 1 or (not self.levels and depth == 1):
            return value - 1 if value - 1 <= self.method.max_skip else None
        return None

    def push(self, label: Label, draft: Draft | None) -> None:
        if label.dotted:
            kept = [
                self.levels[i]
                if i < len(self.levels) and self.levels[i].token == tok
                else Level(i + 1, tok, label.sequence, None)
                for i, tok in enumerate(label.tokens[:-1])
            ]
            self.levels = [*kept, Level(label.depth, label.tokens[-1], label.sequence, draft)]
        else:
            self.levels = [
                *self.levels[: label.depth - 1],
                Level(label.depth, label.tokens[0], label.sequence, draft),
            ]

    def parent_draft(self, depth: int) -> Draft | None:
        for lv in reversed(self.levels[: depth - 1]):
            if lv.draft is not None:
                return lv.draft
        return None


def split_numbered(
    blocks: list[dict[str, Any]], ctx: SplitContext, rules: Rules, method: str = METHOD
) -> SplitResult:
    m = rules.method(method)
    res = SplitResult(method, [], m.key_stability)
    placeholder = rules.table_placeholder
    title = ctx.title or next((b["text"] for b in blocks if b["type"] == "heading"), ctx.doc_id)
    drafts: list[Draft] = []
    title_only: set[int] = set()  # id() of drafts whose own text is a title line
    scope: tuple[str, ...] = ()
    scope_titles: list[str] = []
    context: list[str] = []
    chain = Chain(m, rules)
    stopped = False
    h_count = 0
    cur: Draft | None = None
    pending: list[str] = []

    def new(draft: Draft) -> Draft:
        draft.title_words.extend(pending)
        pending.clear()
        drafts.append(draft)
        return draft

    for b in blocks:
        if b["type"] == "header_footer":
            continue
        text = b["text"]
        marker = next((mk for mk in m.scope_markers if mk.pattern.match(text)), None)
        if marker is not None and is_title_line(b):
            scope = (marker.pattern.match(text).group("label"),)  # type: ignore[union-attr]
            scope_titles, context = [text], []
            chain, stopped, h_count, cur = Chain(m, rules), False, 0, None
            pending.append(text)
            continue
        if is_title_line(b) and matches(text, m.context_labels):
            context = [text]
            pending.append(text)
            continue
        if is_title_line(b) and matches(text, m.unnumbered_headings):
            stopped = stopped or matches(text, m.stop_headings)
            h_count += 1
            path = [title, *scope_titles, *context, text]
            cur = new(Draft(scope, "h." + str(h_count), path, head_line=True))
            cur.add(b, placeholder)
            continue
        label, skipped = None, None
        for candidate in [] if stopped else parse_labels(text, m.styles):
            label, skipped = candidate, chain.accept(candidate)
            if skipped is not None:
                break
        if label is not None and skipped is not None:
            res.skipped += skipped
            if label.depth > m.max_depth:
                chain.push(label, None)
                if cur is None:
                    cur = new(Draft(scope, "0", [title, *scope_titles]))
                cur.add(b, placeholder)
                continue
            parent = chain.parent_draft(label.depth)
            segment = text if is_title_line(b) else label.raw
            parents = [p.section_path[-1] for p in _ancestors(chain, label.depth)]
            tokens = (
                [*chain.path()[: label.depth - 1], *label.tokens[-1:]]
                if not label.dotted
                else list(label.tokens)
            )
            num = ".".join(tokens)
            path = [title, *scope_titles, *context, *parents, segment]
            cur = new(Draft(scope, num, path, number=label.raw, depth=label.depth))
            cur.add(b, placeholder)
            if is_title_line(b):
                title_only.add(id(cur))
            if parent is not None:
                parent.children += 1
            chain.push(label, cur)
            continue
        if cur is None:
            if b["type"] == "heading" and text == title:
                pending.append(text)
                continue
            cur = new(Draft(scope, "0", [title, *scope_titles]))
        cur.add(b, placeholder)

    out: list[Draft] = []
    for i, d in enumerate(drafts):
        if id(d) in title_only and d.children and len(d.lines) == 1:
            drafts[i + 1].title_words.extend(d.lines)  # title only: kept in the children's path
            continue
        out.append(d)
    if pending and out:
        out[-1].title_words.extend(pending)
    return finish(out, ctx, rules, m, res)


def _ancestors(chain: Chain, depth: int) -> list[Draft]:
    return [lv.draft for lv in chain.levels[: depth - 1] if lv.draft is not None]


def split_outline(blocks: list[dict[str, Any]], ctx: SplitContext, rules: Rules) -> SplitResult:
    """Method `outline` (Q06): the numbered chain with the outline styles."""
    return split_numbered(blocks, ctx, rules, "outline")


def outline_markers(blocks: list[dict[str, Any]], rules: Rules) -> tuple[int, int]:
    """(roman / capital title lines, dotted-number title lines) for the outline choice (07 14)."""
    outline = rules.methods.get("outline")
    if outline is None:
        return 0, 0
    top = tuple(s for s in outline.styles if s.sequence in ("roman", "upper_letters"))
    dotted = tuple(s for s in rules.method(METHOD).styles if s.sequence == "digits")
    marks = dots = 0
    for b in blocks:
        if b["type"] in ("header_footer", "table") or not is_title_line(b):
            continue
        if parse_labels(b["text"], top):
            marks += 1
        elif parse_labels(b["text"], dotted):
            dots += 1
    return marks, dots

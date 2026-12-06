"""Method `law_cfr`: 21 CFR § -> first-level paragraph (07-parse-ingest-kb.md 4.2).

Phase 1 has no 21 CFR body in the input, so this method only runs on synthetic fixtures
(D-103). Rules:
- `§ 211.100` starts a section (key number `211.100`); PART / Subpart headings are path only.
- `(a)` is a boundary only when its letter follows the previous first-level letter (`a` first):
  `(i)` after `(h)` is the letter i, any other `(i)` is a lower roman numeral and stays in the
  body. A line `(a)(1) ...` opens `(a)`.
- Text of a section before `(a)` is the clause `{part}.{section}`; a section without paragraphs
  is one clause `{part}.{section}`.
"""

from __future__ import annotations

from typing import Any

from ..rules import Rules
from .common import Draft, SplitContext, SplitResult, finish, match_label, matches

METHOD = "law_cfr"


def _next_letter(prev: str | None, letters: str) -> str:
    if prev is None:
        return letters[0]
    i = letters.find(prev)
    return letters[i + 1] if 0 <= i < len(letters) - 1 else ""


def split_law_cfr(blocks: list[dict[str, Any]], ctx: SplitContext, rules: Rules) -> SplitResult:
    m = rules.method(METHOD)
    res = SplitResult(METHOD, [], m.key_stability)
    placeholder = rules.table_placeholder
    letters = rules.sequences["lower_letters"]
    title = ctx.title or next((b["text"] for b in blocks if b["type"] == "heading"), ctx.doc_id)
    drafts: list[Draft] = []
    context: list[tuple[int, str]] = []
    section: Draft | None = None
    cur: Draft | None = None
    last: str | None = None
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
        label = match_label(text, m.clause_labels)
        if label is not None:
            path = [title, *(t for _, t in context), text]
            section = cur = new(Draft((), label, path, number="§ " + label, head_line=True))
            cur.add(b, placeholder)
            last = None
            continue
        rank = next((i for i, p in enumerate(m.context_labels) if p.match(text)), None)
        if rank is not None and b["type"] == "heading":
            context = [(r, t) for r, t in context if r < rank] + [(rank, text)]
            pending.append(text)
            continue
        para = match_label(text, [m.paragraph_label]) if m.paragraph_label else None
        if section is not None and section.num and para and para == _next_letter(last, letters):
            last = para
            num = section.num + "(" + para + ")"
            path = [*section.section_path, "(" + para + ")"]
            cur = new(Draft((), num, path, number="(" + para + ")"))
            cur.add(b, placeholder)
            section.children += 1
            continue
        if cur is None:
            if b["type"] == "heading" and (text == title or matches(text, m.context_labels)):
                pending.append(text)
                continue
            cur = new(Draft((), "0", [title]))
        cur.add(b, placeholder)

    out: list[Draft] = []
    for i, d in enumerate(drafts):
        if d.children and len(d.lines) == 1:  # heading only: the paragraphs carry it
            drafts[i + 1].title_words.extend(d.lines)
            continue
        out.append(d)
    if pending and out:
        out[-1].title_words.extend(pending)
    return finish(out, ctx, rules, m, res)

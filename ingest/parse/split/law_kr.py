"""Method `law_kr`: one clause per article (07-parse-ingest-kb.md 4.1 · 4.2, LAW · MFDS API).

- Text before 제1조 -> `0`; chapters (편·장·절·관) go to section_path only.
- Scope markers (clause_rules.yaml): 부칙 (only the version's own one: its number or date must
  match the version's promulgation, 4.1), 별표n(의m), 서식n(의m). A scope with articles gives
  one clause per article (`부칙/제1조`); a scope without articles is one clause (`별표1`).
- Old 부칙 printed with the text are not clauses; their blocks are counted in coverage.known.
  If the version's own 부칙 cannot be told apart, no 부칙 clause is made and the version goes to
  review `parse_below` (reason `addendum_unidentified`).
- 부칙 시행일 provisos of the own 부칙 -> `effective_override` of the named articles (4.1); a
  paragraph-level proviso, a relative period or a date before the version's effective date are
  not computed: review `effective_parse_fail`.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from rqa_common.enums import ReviewKind

from ..rules import Override, Rules
from .common import Draft, SplitContext, SplitResult, finish, match_label, matches
from .keys import normalize_segment

METHOD = "law_kr"
_NO_RE = re.compile(r"제\s*([0-9][0-9\-]*)\s*호")
_DATE_RE = re.compile(r"(\d{4})\s*[.\-년]\s*(\d{1,2})\s*[.\-월]\s*(\d{1,2})")
_RANK = "편장절관"
_RANK_RE = re.compile(r"^제\s*\d+\s*(편|장|절|관)")
_TITLE_RE = re.compile(r"\s*\([^)\n]*\)")


def _heading(text: str, patterns: list[re.Pattern[str]]) -> str:
    """`제38조(생산 관리의무)` out of a line that may go on with the body (PDF, HWPX)."""
    first = text.split("\n", 1)[0]
    for p in patterns:
        found = p.match(first)
        if found:
            end = found.end()
            title = _TITLE_RE.match(first, end)
            return first[: title.end() if title else end].strip()
    return first.strip()


def _norm_no(value: str | None) -> str | None:
    if not value:
        return None
    digits = re.sub(r"[^0-9\-]", "", value)
    return digits or None


def addendum_identity(text: str) -> tuple[str | None, str | None]:
    """(promulgation number, ISO date) read from a 부칙 heading such as `부칙 <제20592호, 2024.
    12. 20.>`."""
    no = _NO_RE.search(text)
    day = _DATE_RE.search(text)
    iso = None
    if day:
        try:
            iso = date(int(day.group(1)), int(day.group(2)), int(day.group(3))).isoformat()
        except ValueError:
            iso = None
    return (_norm_no(no.group(1)) if no else None), iso


def own_addendum(headings: list[dict[str, Any]], ctx: SplitContext) -> str | None:
    """block_id of the version's own 부칙 heading, or None when it cannot be told apart."""
    want_no, want_day = _norm_no(ctx.promulgation_no), ctx.published_at
    if not headings or (want_no is None and want_day is None):
        return None
    hits = []
    for b in headings:
        no, day = addendum_identity(b["text"])
        by_no = bool(want_no and no)
        if (by_no and no == want_no) or (not by_no and want_day and day == want_day):
            hits.append(b["block_id"])
    return hits[0] if len(hits) == 1 else None


def _boundary(block: dict[str, Any], ctx: SplitContext) -> bool:
    return not ctx.labelled or bool(block.get("number_label")) or block["type"] == "heading"


def split_law_kr(blocks: list[dict[str, Any]], ctx: SplitContext, rules: Rules) -> SplitResult:
    m = rules.method(METHOD)
    res = SplitResult(METHOD, [], m.key_stability)
    placeholder = rules.table_placeholder
    title = ctx.title or next((b["text"] for b in blocks if b["type"] == "heading"), ctx.doc_id)
    own_markers = [mk.pattern for mk in m.scope_markers if mk.own_only]
    addenda = [
        b
        for b in blocks
        if b["type"] != "header_footer" and _boundary(b, ctx) and matches(b["text"], own_markers)
    ]
    own = own_addendum(addenda, ctx)
    if addenda and own is None:
        res.problems.append((ReviewKind.PARSE_BELOW.value, "addendum_unidentified"))

    drafts: list[Draft] = []
    context: list[tuple[int, str]] = []
    scope: tuple[str, ...] = ()
    scope_draft: Draft | None = None
    cur: Draft | None = None
    skipping = False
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
        boundary = _boundary(b, ctx)
        marker = next((mk for mk in m.scope_markers if boundary and mk.pattern.match(text)), None)
        if marker is not None:
            if marker.own_only and b["block_id"] != own:
                skipping = True
                res.known_block_ids.append(b["block_id"])
                continue
            skipping = False
            label = marker.pattern.match(text).group("label")  # type: ignore[union-attr]
            scope = (label,)
            scope_draft = new(Draft(scope, None, [title, text], head_line=True))
            scope_draft.add(b, placeholder)
            cur = scope_draft
            continue
        if skipping:
            res.known_block_ids.append(b["block_id"])
            continue
        label = match_label(text, m.clause_labels) if boundary else None
        if label is not None:
            path = [
                title,
                *(
                    [scope_draft.section_path[-1]]
                    if scope and scope_draft
                    else [t for _, t in context]
                ),
                _heading(text, m.clause_labels),
            ]
            cur = new(Draft(scope, label, path, number=re.sub(r"\s+", "", label), head_line=True))
            cur.add(b, placeholder)
            if scope_draft is not None and scope:
                scope_draft.children += 1
            continue
        if boundary and b["type"] == "heading" and not scope and matches(text, m.context_labels):
            rank = _RANK_RE.match(text)
            kind = _RANK.index(rank.group(1)) if rank else len(_RANK)
            context = [(r, t) for r, t in context if r < kind] + [(kind, text)]
            pending.append(text)
            continue
        if cur is None:
            if b["type"] == "heading" and text == title:
                pending.append(text)
                continue
            cur = new(Draft((), "0", [title]))
        cur.add(b, placeholder)

    drafts = _settle_scopes(drafts)
    if pending and drafts:
        drafts[-1].title_words.extend(pending)
    if m.effective_override is not None:
        _overrides(drafts, m.effective_override, ctx, rules, res)
    return finish(drafts, ctx, rules, m, res)


def _settle_scopes(drafts: list[Draft]) -> list[Draft]:
    """A scope with articles keeps no scope clause unless it has its own body (`scope/0`)."""
    out: list[Draft] = []
    for i, d in enumerate(drafts):
        if d.num is None and d.children:
            if len(d.lines) > 1:
                d.num = "0"
                out.append(d)
            else:
                drafts[i + 1].title_words.extend(d.lines)
            continue
        out.append(d)
    return out


def _overrides(
    drafts: list[Draft], ov: Override, ctx: SplitContext, rules: Rules, res: SplitResult
) -> None:
    """Provisos of the own 부칙 -> effective_override of main-text articles (4.1)."""
    main = {normalize_segment(d.num, rules): d for d in drafts if not d.scope and d.num}
    for d in drafts:
        if not d.scope or not d.scope[0].replace(" ", "").startswith("부칙"):
            continue
        for found in ov.proviso.finditer(d.text):
            targets, when = found.group("targets"), found.group("when")
            if ov.sub_unit is not None and ov.sub_unit.search(targets):
                res.problems.append((ReviewKind.EFFECTIVE_PARSE_FAIL.value, "sub_unit_proviso"))
                continue
            day = ov.date.search(when)
            if day is None:
                res.problems.append((ReviewKind.EFFECTIVE_PARSE_FAIL.value, "relative_date"))
                continue
            try:
                iso = date(
                    int(day.group("y")), int(day.group("m")), int(day.group("d"))
                ).isoformat()
            except ValueError:
                res.problems.append((ReviewKind.EFFECTIVE_PARSE_FAIL.value, "bad_date"))
                continue
            if ctx.effective_at and iso < ctx.effective_at:
                res.problems.append((ReviewKind.EFFECTIVE_PARSE_FAIL.value, "before_effective"))
                continue
            for label in _targets(targets, ov, rules):
                if label in main:
                    main[label].effective_override = iso


def _targets(text: str, ov: Override, rules: Rules) -> list[str]:
    """`제5조부터 제7조까지` and lists such as `제3조, 제4조 및 제9조의2` -> normalized labels."""
    out: list[str] = []
    for r in ov.range.finditer(text):
        out.extend("제" + str(n) + "조" for n in range(int(r.group("a")), int(r.group("b")) + 1))
    rest = ov.range.sub(" ", text)
    out.extend(normalize_segment(a.group("label"), rules) for a in ov.article.finditer(rest))
    return out

"""National law Open API XML -> blocks (07-parse-ingest-kb.md 2 ①, method law_kr).

Two body shapes, read with defusedxml:
- `법령` (target=law): `기본정보` + `조문/조문단위` (조문여부 = 조문 | 전문, 항 · 호 · 목
  elements) + `부칙/부칙단위` + `별표/별표단위`.
- `AdmRulService` (target=admrul): `행정규칙기본정보` + repeated `조문내용` texts + `부칙` +
  `별표/별표단위`.
Article, chapter, 부칙 and 별표 labels come from the structure (`labelled = True`), so the
splitter does not guess numbers from free text. Every 부칙 heading carries its own promulgation
number and date (`부칙 <제20592호, 2024. 12. 20.>`) so the splitter can keep only the version's
own 부칙 (07 4.1). `api_fields` (same keys as the collect API client) feed identify_dates.

TODO(H-29): element names are the received design's reading of the API, not yet checked on a
real response. After the first tests/live run, cut a real body down to a short fixture.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any
from xml.etree.ElementTree import Element

from ..blocks import AdapterError, AdapterOutput, BlockList, clean_text

ADAPTER = "api_xml"
_ARTICLE_HEAD_RE = re.compile(
    r"^(?P<label>제\s*\d+\s*조(?:\s*의\s*\d+)?)(?=\(|\s|$)\s*(?P<title>\([^)]*\))?\s*(?P<rest>.*)$",
    re.S,
)
_CHAPTER_RE = re.compile(r"^제\s*\d+\s*(편|장|절|관)(\s|$)")
_ADDENDUM_HEAD_RE = re.compile(r"^부\s*칙\b.*$")
_HANG_RE = re.compile(r"^[①-⑳]")
_ITEM_RE = re.compile(r"^(\d+\.|[가-하]\.|\d+\)|[가-하]\))\s")


def _t(node: Element | None, tag: str) -> str:
    if node is None:
        return ""
    found = node.find(tag)
    return clean_text("".join(found.itertext())) if found is not None else ""


def _all_text(node: Element | None) -> str:
    return "" if node is None else "\n".join(t for t in node.itertext() if t.strip())


def _iso(yyyymmdd: str) -> str | None:
    digits = re.sub(r"\D", "", yyyymmdd or "")
    if len(digits) == 8:
        return digits[:4] + "-" + digits[4:6] + "-" + digits[6:]
    return None


def _addendum_heading(no: str, day: str) -> str:
    parts = []
    if no:
        n = no.strip()
        parts.append(n if n.startswith("제") else "제" + n + ("" if n.endswith("호") else "호"))
    iso = _iso(day)
    if iso:
        y, m, d = iso.split("-")
        parts.append(f"{y}. {int(m)}. {int(d)}.")
    return "부칙" + (" <" + ", ".join(parts) + ">" if parts else "")


def _article(bl: BlockList, text: str, ref: str, *, number: str = "", title: str = "") -> None:
    """One article: heading `제n조(제목)` + the rest of its first line as a paragraph."""
    m = _ARTICLE_HEAD_RE.match(text)
    if m:
        label = re.sub(r"\s+", "", m.group("label"))
        head = label + (m.group("title") or "")
        rest = m.group("rest")
    else:
        label, head, rest = number, number + (f"({title})" if title else ""), text
    bl.add("heading", head, level=3, number_label=label or None, ref=ref)
    _lines(bl, rest, ref)


def _lines(bl: BlockList, text: str, ref: str) -> None:
    """Body lines: ① paragraphs, `1.` / `가.` items; numbers stay in the text."""
    for line in clean_text(text).split("\n") if text else []:
        if _ITEM_RE.match(line):
            bl.add("list_item", line, ref=ref)
        else:
            bl.add("paragraph", line, ref=ref)


def _korean_text(bl: BlockList, text: str, ref: str) -> None:
    """Free legal text (admrul articles, 부칙 bodies): article lines start a heading."""
    lines = clean_text(text).split("\n") if text else []
    for line in lines:
        if _ARTICLE_HEAD_RE.match(line) and not _HANG_RE.match(line):
            _article(bl, line, ref)
        elif _CHAPTER_RE.match(line):
            bl.add("heading", line, level=2, ref=ref)
        else:
            _lines(bl, line, ref)


def _addenda(bl: BlockList, units: Iterable[tuple[Element, str]]) -> None:
    for unit, ref in units:
        no = _t(unit, "부칙공포번호")
        day = _t(unit, "부칙공포일자")
        bl.add("heading", _addendum_heading(no, day), level=2, number_label="부칙", ref=ref)
        body = _all_text(unit.find("부칙내용"))
        lines = clean_text(body).split("\n") if body else []
        if lines and _ADDENDUM_HEAD_RE.match(lines[0]):
            lines = lines[1:]  # the body repeats the heading line
        _korean_text(bl, "\n".join(lines), ref)


def _annexes(bl: BlockList, root: Element) -> None:
    for i, unit in enumerate(root.iter("별표단위")):
        ref = "별표단위[" + str(i) + "]"
        no = str(int(_t(unit, "별표번호") or "0"))
        branch = int(_t(unit, "별표가지번호") or "0")
        kind = _t(unit, "별표구분") or "별표"
        title = _t(unit, "별표제목")
        suffix = ("의" + str(branch)) if branch else ""
        if kind.startswith("서식"):
            label, head = "서식" + no + suffix, "[별지 제" + no + "호" + suffix + "서식]"
        else:
            label, head = "별표" + no + suffix, "[별표 " + no + suffix + "]"
        bl.add(
            "heading", head + (" " + title if title else ""), level=2, number_label=label, ref=ref
        )
        for line in clean_text(_all_text(unit.find("별표내용"))).split("\n"):
            bl.add("paragraph", line, ref=ref)


def _law(root: Element) -> AdapterOutput:
    info = root.find("기본정보")
    title = _t(info, "법령명_한글") or _t(info, "법령명한글")
    bl = BlockList(ADAPTER)
    bl.add("heading", title, level=1, ref="기본정보")
    for i, unit in enumerate(root.iter("조문단위")):
        ref = "조문단위[" + str(i) + "]"
        content = _t(unit, "조문내용")
        if _t(unit, "조문여부") == "전문":
            bl.add("heading", content, level=2, ref=ref)
            continue
        branch = _t(unit, "조문가지번호")
        number = "제" + _t(unit, "조문번호") + "조" + ("의" + branch if branch else "")
        _article(bl, content, ref, number=number, title=_t(unit, "조문제목"))
        for hang in unit.findall("항"):
            bl.add(
                "paragraph", _t(hang, "항내용"), number_label=_t(hang, "항번호") or None, ref=ref
            )
            for ho in hang.findall("호"):
                bl.add(
                    "list_item", _t(ho, "호내용"), number_label=_t(ho, "호번호") or None, ref=ref
                )
                for mok in ho.findall("목"):
                    bl.add(
                        "list_item",
                        _t(mok, "목내용"),
                        number_label=_t(mok, "목번호") or None,
                        ref=ref,
                    )
    _addenda(bl, ((u, "부칙단위[" + str(i) + "]") for i, u in enumerate(root.iter("부칙단위"))))
    _annexes(bl, root)
    fields = {
        "effective_date": _iso(_t(info, "시행일자")),
        "published_at": _iso(_t(info, "공포일자")),
        "promulgation_no": _t(info, "공포번호") or None,
        "revision_kind": _t(info, "제개정구분") or _t(info, "제개정구분명") or None,
        "repealed_date": _iso(_t(info, "폐지일자")),
    }
    return _output(bl, title, fields)


def _admrul(root: Element) -> AdapterOutput:
    info = root.find("행정규칙기본정보")
    title = _t(info, "행정규칙명")
    bl = BlockList(ADAPTER)
    bl.add("heading", title, level=1, ref="행정규칙기본정보")
    for i, node in enumerate(root.findall("조문내용")):
        _korean_text(bl, _all_text(node), "조문내용[" + str(i) + "]")
    units = list(root.iter("부칙단위")) or [
        n for n in root.findall("부칙") if n.find("부칙내용") is not None
    ]
    _addenda(bl, ((u, "부칙[" + str(i) + "]") for i, u in enumerate(units)))
    _annexes(bl, root)
    fields = {
        "effective_date": _iso(_t(info, "시행일자")),
        "published_at": _iso(_t(info, "발령일자")),
        "promulgation_no": _t(info, "발령번호") or None,
        "revision_kind": _t(info, "제개정구분명") or None,
        "repealed_date": _iso(_t(info, "폐지일자")),
    }
    return _output(bl, title, fields)


def _output(bl: BlockList, title: str, fields: dict[str, Any]) -> AdapterOutput:
    if len(bl.items) <= 1:
        raise AdapterError(ADAPTER, "no articles in the API body")
    return AdapterOutput(
        blocks=bl.items,
        adapter=ADAPTER,
        title=title or None,
        api_fields={k: v for k, v in fields.items() if v},
        labelled=True,
    )


def parse_api_xml(data: bytes) -> AdapterOutput:
    """Blocks of a law / admrul API body. AdapterError when it is neither shape."""
    from defusedxml import ElementTree
    from defusedxml.common import DefusedXmlException

    try:
        root = ElementTree.fromstring(data)
    except (ElementTree.ParseError, DefusedXmlException) as e:
        raise AdapterError(ADAPTER, "unreadable XML: " + type(e).__name__) from None
    if root.tag == "법령" or root.find("기본정보") is not None:
        return _law(root)
    if root.tag == "AdmRulService" or root.find("행정규칙기본정보") is not None:
        return _admrul(root)
    raise AdapterError(ADAPTER, "unknown API body root " + repr(root.tag))

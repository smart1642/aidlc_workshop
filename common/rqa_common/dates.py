"""Date identification by code rules (06-collect-dates.md 10, P03 · CL-03, D-035 · D-038 · D-102).

`identify_dates` reads the enacted / effective / revised / published dates, the version label
and the repeal date of one document from the inputs collect and parse both have (API fields,
the page HTML, the head and tail of the body text, the file name). Per field it keeps the
candidate of the strongest evidence (10.2):

    api_field > text_effective > page_field > text > file_name > collection

Who runs (D-102): API fields and the generic extractors built into this module (effective
phrases, other body dates, file-name dates) always run. A source's `date_rules.fields` run only
with `approved: true` (H-30), except `where: api` rules, which are field mappings and always
run. No LLM is involved and a date is never made up (10.5): calendar check, a year floor, no
day/month-ambiguous forms, no month-only dates, no relative phrases, future dates only from
effective phrases, effective phrases older than the document date are old history.

Collect (provisional) and parse (final) call the same function with the same inputs.
`python -m rqa_common.dates explain ...` prints every candidate and why it was dropped.
Python 3.9 syntax (Glue).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Optional

from rqa_common.enums import CheckNeeded, DateBasis, DatePick, DateWhere, Kind, VersionBasis
from rqa_common.errors import ConfigError, ForbiddenError

# Changing the extraction logic changes this value: the date signature `dates_sig` then changes
# and collect recomputes the dates of stored versions without making a new version (7.2).
DATES_VERSION = "p03-1"
SNIPPET_MAX_CHARS = 300  # code points (D-035)
# Start value of the `collection` evidence; the live value is dates.confidence.collection.
COLLECTION_CONFIDENCE = 0.3
KST = timezone(timedelta(hours=9))

# Evidence rank: lower is stronger (10.2).
BASIS_RANK: dict[str, int] = {
    DateBasis.API_FIELD.value: 1,
    DateBasis.TEXT_EFFECTIVE.value: 2,
    DateBasis.PAGE_FIELD.value: 3,
    DateBasis.TEXT.value: 4,
    DateBasis.FILE_NAME.value: 5,
    DateBasis.COLLECTION.value: 6,
}
DATE_FIELDS = ("enacted_date", "effective_date", "revised_date", "published_at")
# The representative evidence of a row: the first filled field of this order (10.2).
REPRESENTATIVE_ORDER = ("effective_date", "revised_date", "enacted_date", "published_at")
# A future date is kept only for these (basis, field) pairs (10.5 "미래 날짜").
FUTURE_OK = frozenset(
    {
        (DateBasis.TEXT_EFFECTIVE.value, "effective_date"),
        (DateBasis.API_FIELD.value, "effective_date"),
        (DateBasis.API_FIELD.value, "repealed_date"),
    }
)

# Candidate `rejected` values (10.1). `not_picked`: same rank as the chosen one, dropped by
# the `pick` rule (D-113).
REJECT_BEFORE_MIN_YEAR = "before_min_year"
REJECT_FUTURE = "future"
REJECT_OLD_HISTORY = "old_history"
REJECT_AMBIGUOUS = "ambiguous_order"
REJECT_MONTH_ONLY = "month_only"
REJECT_RELATIVE = "relative"
REJECT_LOWER_RANK = "lower_rank"
REJECT_NOT_PICKED = "not_picked"
FIRST_DATE_RULE = "text_first_date"


# --- limits (config/thresholds.yaml dates.*) ---------------------------------------------------


@dataclass(frozen=True)
class DateLimits:
    """The dates.* start values (config/thresholds.yaml, 10.1 · 10.2 · 10.4 · 10.5)."""

    text_head_chars: int
    text_tail_chars: int
    min_year: int
    conflict_days: int
    label_window_chars: int
    low_confidence: float
    confidence: Mapping[str, float]

    @classmethod
    def from_thresholds(cls, t: Mapping[str, Any]) -> DateLimits:
        return cls(
            text_head_chars=int(t["dates.text_head_chars"]),
            text_tail_chars=int(t["dates.text_tail_chars"]),
            min_year=int(t["dates.min_year"]),
            conflict_days=int(t["dates.conflict_days"]),
            label_window_chars=int(t["dates.label_window_chars"]),
            low_confidence=float(t["dates.low_confidence"]),
            confidence={b: float(t["dates.confidence." + b]) for b in BASIS_RANK},
        )


def default_limits() -> DateLimits:
    """Limits from the bundle's config/thresholds.yaml."""
    from rqa_common.config import thresholds

    return DateLimits.from_thresholds(thresholds())


def split_text(text: str, limits: DateLimits) -> tuple[str, Optional[str]]:
    """(text_head, text_tail) of a body; the tail is None when the body is short (10.1)."""
    head = text[: limits.text_head_chars]
    if len(text) <= limits.text_head_chars + limits.text_tail_chars:
        return head, None
    return head, text[-limits.text_tail_chars :]


# --- result ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class DateResult:
    """Output of identify_dates (10.1). Empty date fields are None."""

    enacted_date: Optional[str] = None
    effective_date: Optional[str] = None
    revised_date: Optional[str] = None
    published_at: Optional[str] = None
    version_label: Optional[str] = None
    repealed_date: Optional[str] = None
    date_basis: str = DateBasis.COLLECTION.value
    date_snippet: str = ""
    confidence: float = COLLECTION_CONFIDENCE
    check_needed: tuple[str, ...] = ()
    candidates: tuple[dict[str, Any], ...] = field(default_factory=tuple)
    version_basis: str = VersionBasis.COLLECTION.value

    def date_fields(self) -> dict[str, Optional[str]]:
        """The five registry date fields (10.6) plus the repeal date."""
        return {
            "enacted_date": self.enacted_date,
            "effective_date": self.effective_date,
            "revised_date": self.revised_date,
            "published_at": self.published_at,
            "version_label": self.version_label,
            "repealed_date": self.repealed_date,
        }


# --- date forms (10.7 "형식") ------------------------------------------------------------------

_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_MON = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?"
    r"|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
)
_ORD = r"(?:st|nd|rd|th)?"
# Tried in this order at each position: full dates before partial or ambiguous ones.
_FORMS: tuple[tuple[str, str], ...] = (
    ("ko", r"(?P<ko_y>\d{4})\s*년\s*(?P<ko_m>\d{1,2})\s*월\s*(?P<ko_d>\d{1,2})\s*일"),
    (
        "dot",
        r"(?<![\d.])(?P<dot_y>\d{4})\s*\.\s*(?P<dot_m>\d{1,2})\s*\.\s*(?P<dot_d>\d{1,2})"
        r"(?!\d)(?:\s*\.)?",
    ),
    (
        "iso",
        r"(?<!\d)(?P<iso_y>\d{4})(?P<iso_s>[-_/])(?P<iso_m>\d{1,2})(?P=iso_s)"
        r"(?P<iso_d>\d{1,2})(?!\d)",
    ),
    (
        "compact",
        r"(?<!\d)(?P<c_y>(?:19|20)\d{2})(?P<c_m>0[1-9]|1[0-2])(?P<c_d>0[1-9]|[12]\d|3[01])(?!\d)",
    ),
    (
        "dmy",
        r"(?<![\w])(?P<dmy_d>\d{1,2})" + _ORD + r"\s+(?P<dmy_m>" + _MON + r")\s*,?\s+"
        r"(?P<dmy_y>\d{4})(?!\d)",
    ),
    (
        "mdy",
        r"(?<![\w])(?P<mdy_m>" + _MON + r")\s+(?P<mdy_d>\d{1,2})" + _ORD + r"\s*,?\s+"
        r"(?P<mdy_y>\d{4})(?!\d)",
    ),
    (
        "amb",
        r"(?<![\d.])(?P<amb_a>\d{1,2})(?P<amb_s>[-/.])(?P<amb_b>\d{1,2})(?P=amb_s)"
        r"(?P<amb_y>\d{4})(?!\d)",
    ),
    ("ko_ym", r"(?P<kym_y>\d{4})\s*년\s*(?P<kym_m>\d{1,2})\s*월(?!\s*\d)"),
    ("ym", r"(?<![\d.])(?P<ym_y>\d{4})[-./](?P<ym_m>\d{1,2})(?!\d)(?![-./]\d)(?!\s*호)"),
    ("my", r"(?<![\w])(?P<my_m>" + _MON + r")\s*,?\s+(?P<my_y>\d{4})(?!\d)"),
)
DATE_RE = re.compile("|".join("(?P<" + name + ">" + rx + ")" for name, rx in _FORMS), re.IGNORECASE)


def _unnamed(rx: str) -> str:
    return re.sub(r"\(\?P<\w+>", "(?:", re.sub(r"\(\?P=\w+\)", "[-_/.]", rx))


# The same forms without group names, to embed in the phrase patterns below.
ANY_DATE = "(?:" + "|".join(_unnamed(rx) for _, rx in _FORMS) + ")"
# File names: year-first forms only (10.2 basis 5).
_FILE_FORMS = frozenset({"dot", "iso", "compact"})
_PARTIAL = {"ko_ym": ("kym_y", "kym_m"), "ym": ("ym_y", "ym_m"), "my": ("my_y", "my_m")}
_FULL = {
    "ko": ("ko_y", "ko_m", "ko_d"),
    "dot": ("dot_y", "dot_m", "dot_d"),
    "iso": ("iso_y", "iso_m", "iso_d"),
    "compact": ("c_y", "c_m", "c_d"),
    "dmy": ("dmy_y", "dmy_m", "dmy_d"),
    "mdy": ("mdy_y", "mdy_m", "mdy_d"),
}


@dataclass(frozen=True)
class Found:
    """One date-looking text: `value` is ISO, or None when `reject` says why it is not used."""

    value: Optional[str]
    raw: str
    start: int
    end: int
    reject: Optional[str] = None


def _month_number(word: str) -> int:
    if word.isdigit():
        return int(word)
    return _MONTHS.index(word.lower().rstrip(".")[:3]) + 1


def _ymd(y: str, m: str, d: str) -> Optional[date]:
    try:
        return date(int(y), _month_number(m), int(d))
    except ValueError:
        return None


def _found_of(m: re.Match[str], min_year: int) -> Optional[Found]:
    kind = str(m.lastgroup)
    raw, start, end = m.group(0), m.start(), m.end()
    if kind == "amb":
        return Found(None, raw, start, end, REJECT_AMBIGUOUS)
    if kind in _PARTIAL:
        y_key, m_key = _PARTIAL[kind]
        if not 1 <= _month_number(m.group(m_key)) <= 12:
            return None
        why = REJECT_BEFORE_MIN_YEAR if int(m.group(y_key)) < min_year else REJECT_MONTH_ONLY
        return Found(None, raw, start, end, why)
    y_key, m_key, d_key = _FULL[kind]
    day = _ymd(m.group(y_key), m.group(m_key), m.group(d_key))
    if day is None:
        return None  # not a calendar date: not a candidate at all
    if day.year < min_year:
        return Found(None, raw, start, end, REJECT_BEFORE_MIN_YEAR)
    return Found(day.isoformat(), raw, start, end)


def find_dates(text: str, *, min_year: int = 1950, file_name: bool = False) -> list[Found]:
    """Every date-looking text of `text`, left to right. Invalid calendar dates are skipped;
    with `file_name` only the year-first forms count."""
    out: list[Found] = []
    for m in DATE_RE.finditer(text):
        if file_name and m.lastgroup not in _FILE_FORMS:
            continue
        found = _found_of(m, min_year)
        if found is not None:
            out.append(found)
    return out


def first_date(text: str, *, min_year: int = 1950) -> Optional[Found]:
    """The first full date of `text`, else the first rejected date-looking text, else None."""
    founds = find_dates(text, min_year=min_year)
    for found in founds:
        if found.value is not None:
            return found
    return founds[0] if founds else None


def clean_snippet(text: str) -> str:
    """Line breaks and space runs to one space, at most 300 code points (D-035)."""
    return re.sub(r"\s+", " ", text).strip()[:SNIPPET_MAX_CHARS]


# --- generic extractors (always run, D-102) ----------------------------------------------------


@dataclass(frozen=True)
class Rule:
    """One generic extractor: a phrase whose group `date` holds the date."""

    rule_id: str
    field: str
    basis: str
    pattern: re.Pattern[str]
    pick: str = DatePick.FIRST.value
    relative: bool = False  # a relative expression: recorded, never computed
    on_publication: bool = False  # "공포한 날부터 시행": the API promulgation date if any


def _rule(
    rule_id: str,
    fld: str,
    basis: str,
    rx: str,
    pick: str = DatePick.FIRST.value,
    *,
    relative: bool = False,
    on_publication: bool = False,
) -> Rule:
    pattern = re.compile(rx.replace("{D}", ANY_DATE), re.IGNORECASE)
    return Rule(rule_id, fld, basis, pattern, pick, relative, on_publication)


_EFF = DateBasis.TEXT_EFFECTIVE.value
_TXT = DateBasis.TEXT.value
_SEP = r"\s*[:\uff1a]?\s*"  # ASCII or full-width colon
GENERIC_RULES: tuple[Rule, ...] = (
    # effective phrases (basis 2)
    _rule("ko_bracket_effective", "effective_date", _EFF, r"\[\s*시행\s*(?P<date>{D})\s*\]"),
    _rule(
        "ko_effective_from",
        "effective_date",
        _EFF,
        r"(?P<date>{D})\s*(?:부터는?|에)\s*시행",
    ),
    _rule(
        "ko_effective_label", "effective_date", _EFF, r"시행\s*일(?:자)?" + _SEP + r"(?P<date>{D})"
    ),
    _rule(
        "ko_effective_on_publication",
        "effective_date",
        _EFF,
        r"(?P<date>(?:공포|발령|고시|공고)한\s*날(?:로)?\s*부터)\s*시행",
        on_publication=True,
    ),
    _rule(
        "ko_effective_relative",
        "effective_date",
        _EFF,
        r"(?P<date>(?:공포|발령|고시|공고|게재)\S{0,3}\s*(?:후|부터|이후)\s*\d+\s*(?:년|개월|일)"
        r"(?:이|가)?\s*(?:경과한|지난)?\s*날?)",
        relative=True,
    ),
    _rule(
        "en_coming_into_effect",
        "effective_date",
        _EFF,
        r"Date\s+(?:for|of)\s+coming\s+into\s+(?:effect|force)" + _SEP + r"(?P<date>{D})",
    ),
    _rule(
        "en_deadline_operation",
        "effective_date",
        _EFF,
        r"Deadline\s+for\s+coming\s+into\s+operation" + _SEP + r"(?P<date>{D})",
        DatePick.LATEST.value,
    ),
    _rule(
        "en_effective",
        "effective_date",
        _EFF,
        r"(?:Legal\s+)?effective\s+(?:date|from|as\s+of|on)" + _SEP + r"(?:on\s+)?(?P<date>{D})",
    ),
    _rule(
        "en_into_force_on",
        "effective_date",
        _EFF,
        r"(?:enter|enters|entered|come|comes|came)\s+into\s+(?:force|effect|operation)\s+on\s+"
        r"(?P<date>{D})",
    ),
    _rule(
        "en_effective_relative",
        "effective_date",
        _EFF,
        r"(?:effective|into\s+(?:force|effect|operation))[^.\n]{0,40}?"
        r"(?P<date>\b\d+\s+(?:days?|months?|years?)\s+(?:after|following|from)\b)",
        relative=True,
    ),
    # other document dates (basis 4)
    _rule(
        "en_first_published",
        "enacted_date",
        _TXT,
        r"First\s+(?:published|issued)\s*(?:on)?" + _SEP + r"(?P<date>{D})",
    ),
    _rule("ko_enacted", "enacted_date", _TXT, r"제\s*정" + _SEP + r"(?P<date>{D})"),
    _rule(
        "en_revised",
        "revised_date",
        _TXT,
        r"(?:Last\s+)?(?:revised|updated|content\s+current\s+as\s+of)\s*(?:on)?"
        + _SEP
        + r"(?P<date>{D})",
        DatePick.LATEST.value,
    ),
    _rule(
        "ko_revised",
        "revised_date",
        _TXT,
        r"개\s*정" + _SEP + r"(?P<date>{D})",
        DatePick.LATEST.value,
    ),
    _rule(
        "en_published",
        "published_at",
        _TXT,
        r"(?:Document\s+issued\s+on|Issued\s+on|Adopted\s+on|Step\s*4\s+version\s+dated"
        r"|Date\s+of\s+(?:publication|issue)|Published\s+on|Published\s*:)"
        + _SEP
        + r"(?P<date>{D})",
    ),
    _rule(
        "ko_published",
        "published_at",
        _TXT,
        r"(?:발행|고시|공고|등록|발령|공포)\s*일(?:자)?" + _SEP + r"(?P<date>{D})",
    ),
)
# Korean law header: "[식품의약품안전처고시 제2024-50호, 2024. 7. 15., 일부개정]".
KO_HEADER_RE = re.compile(
    r"\[(?P<label>[^\[\]\n]{0,60}?제\s*[\d\-]+\s*호)\s*,\s*(?P<date>"
    + ANY_DATE
    + r")\s*,\s*(?P<kind>[^\]\n]{1,10})\]"
)


# --- a small HTML reader for `where: page` rules -----------------------------------------------


@dataclass
class _Node:
    tag: str
    attrs: dict[str, str]
    parent: Optional[_Node]
    children: list[_Node] = field(default_factory=list)
    texts: list[str] = field(default_factory=list)

    def text(self) -> str:
        parts = [*self.texts, *(child.text() for child in self.children)]
        return " ".join(p.strip() for p in parts if p.strip())


_VOID = frozenset({"br", "hr", "img", "input", "meta", "link", "area", "base", "col", "wbr"})


class _Tree(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("#root", {}, None)
        self.cur = self.root
        self.nodes: list[_Node] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        node = _Node(tag.lower(), {k.lower(): (v or "") for k, v in attrs}, self.cur)
        self.cur.children.append(node)
        self.nodes.append(node)
        if node.tag not in _VOID:
            self.cur = node

    def handle_endtag(self, tag: str) -> None:
        node: Optional[_Node] = self.cur
        while node is not None and node.tag != tag.lower():
            node = node.parent
        if node is not None and node.parent is not None:
            self.cur = node.parent

    def handle_data(self, data: str) -> None:
        if self.cur.tag not in ("script", "style"):
            self.cur.texts.append(data)


_SIMPLE_RE = re.compile(
    r"(?P<tag>[a-zA-Z][\w-]*|\*)?"
    r"(?P<rest>(?:[.#][\w-]+|\[[\w-]+(?:=(?:\"[^\"]*\"|'[^']*'|[^\]]*))?\])*)"
)
_PART_RE = re.compile(r"([.#])([\w-]+)|\[([\w-]+)(?:=(\"[^\"]*\"|'[^']*'|[^\]]*))?\]")


def _simple_match(node: _Node, simple: str) -> bool:
    m = _SIMPLE_RE.fullmatch(simple)
    if not m:
        raise ConfigError("unsupported CSS selector part: " + repr(simple))
    tag = m.group("tag")
    if tag and tag != "*" and node.tag != tag.lower():
        return False
    for part in _PART_RE.finditer(m.group("rest") or ""):
        sigil, name, attr, value = part.groups()
        if sigil == "." and name not in node.attrs.get("class", "").split():
            return False
        if sigil == "#" and node.attrs.get("id") != name:
            return False
        if attr is not None:
            have = node.attrs.get(attr.lower())
            if have is None or (value is not None and have != value.strip("\"'")):
                return False
    return True


def select(html: str, selector: str) -> list[str]:
    """Texts of the elements matching a small CSS subset: tag · .class · #id · [attr] ·
    [attr=v] and the descendant combinator (space). Anything else raises ConfigError
    (06-collect-dates.md 10.4, static HTML in phase 1)."""
    parts = selector.split()
    if not parts or any(c in selector for c in ">+~,:"):
        raise ConfigError("unsupported CSS selector: " + repr(selector))
    for simple in parts:
        if not _SIMPLE_RE.fullmatch(simple):
            raise ConfigError("unsupported CSS selector part: " + repr(simple))
    tree = _Tree()
    tree.feed(html)
    tree.close()
    out: list[str] = []
    for node in tree.nodes:
        if not _simple_match(node, parts[-1]):
            continue
        anc = node.parent
        ok = True
        for simple in reversed(parts[:-1]):
            while anc is not None and (anc.tag == "#root" or not _simple_match(anc, simple)):
                anc = anc.parent
            if anc is None:
                ok = False
                break
            anc = anc.parent
        if ok:
            out.append(node.text())
    return out


# --- candidates ----------------------------------------------------------------------------------


@dataclass
class _Cand:
    field: str
    value: Optional[str]
    basis: str
    snippet: str
    rejected: Optional[str]
    rule: str
    pick: str
    order: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "field": self.field,
            "value": self.value,
            "basis": self.basis,
            "snippet": self.snippet,
            "rejected": self.rejected,
            "rule": self.rule,
        }


class _Collector:
    def __init__(self, limits: DateLimits, today: date) -> None:
        self.limits = limits
        self.today = today
        self.items: list[_Cand] = []
        self.labels: list[tuple[int, int, str]] = []  # (rank, order, version label)

    def add(
        self,
        fld: str,
        basis: str,
        snippet: str,
        rule: str,
        pick: str = DatePick.FIRST.value,
        *,
        found: Optional[Found] = None,
        value: Optional[str] = None,
        rejected: Optional[str] = None,
    ) -> None:
        if found is not None:
            value, rejected = found.value, found.reject
        if rejected is None and value is not None:
            day = date.fromisoformat(value)
            if day.year < self.limits.min_year:
                rejected = REJECT_BEFORE_MIN_YEAR
            elif day > self.today and (basis, fld) not in FUTURE_OK:
                rejected = REJECT_FUTURE
        cand = _Cand(
            fld, value, basis, clean_snippet(snippet), rejected, rule, pick, len(self.items)
        )
        self.items.append(cand)

    def label(self, rank: int, text: str) -> None:
        text = clean_snippet(text)
        if text:
            self.labels.append((rank, len(self.labels), text))


def _around(text: str, start: int, end: int, pad: int = 40) -> str:
    return text[max(0, start - pad) : min(len(text), end + pad)]


def _is_proviso(text: str, start: int) -> bool:
    """`다만, 제n조의 개정규정은 …부터 시행` is a clause-level date (07-parse-ingest-kb.md), not
    the document's: the sentence before the match holds `다만`."""
    window = text[max(0, start - 80) : start]
    cut = max(window.rfind("다."), window.rfind("\n"))
    return "다만" in (window[cut + 1 :] if cut >= 0 else window)


def _api_value(raw: Any, fmt: Optional[str] = None) -> Optional[str]:
    text = str(raw if raw is not None else "").strip()
    if not text:
        return None
    if fmt:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            return None
    m = re.fullmatch(r"(\d{4})-?(\d{2})-?(\d{2})", text)
    day = _ymd(m.group(1), m.group(2), m.group(3)) if m else None
    return day.isoformat() if day else None


# API field name -> our field. The English names come from ingest/collect/lawapi.api_fields; the
# Korean names are Law Open API elements (TODO(H-29): confirm on a real response).
API_FIELD_MAP: dict[str, str] = {
    "enacted_date": "enacted_date",
    "effective_date": "effective_date",
    "revised_date": "revised_date",
    "published_at": "published_at",
    "repealed_date": "repealed_date",
    "제정일자": "enacted_date",
    "시행일자": "effective_date",
    "공포일자": "published_at",
    "발령일자": "published_at",
    "폐지일자": "repealed_date",
}


def _from_api(col: _Collector, api: Mapping[str, Any]) -> Optional[str]:
    """API date fields (basis 1). Returns the promulgation date ("공포한 날부터 시행")."""
    basis = DateBasis.API_FIELD.value
    published: Optional[str] = None
    for key, fld in API_FIELD_MAP.items():
        value = _api_value(api.get(key))
        if value is None:
            continue
        col.add(fld, basis, key + ": " + str(api[key]), "api:" + key, value=value)
        if fld == "published_at":
            published = value
    kind = str(api.get("revision_kind") or api.get("제개정구분명") or "")
    target = "enacted_date" if "제정" in kind else "revised_date" if "개정" in kind else None
    if published and target:
        col.add(target, basis, "revision_kind: " + kind, "api:revision_kind", value=published)
    number = str(api.get("promulgation_no") or api.get("공포번호") or api.get("발령번호") or "")
    if api.get("version_label"):
        col.label(1, str(api["version_label"]))
    elif number:
        col.label(1, number if number.startswith("제") else "제" + number + "호")
    return published


def _from_text(
    col: _Collector, texts: Sequence[tuple[str, str]], api_published: Optional[str]
) -> None:
    """Generic extractors over the head and the tail of the body (basis 2 and 4)."""
    for where, text in texts:
        used: list[tuple[int, int]] = []  # spans read by a phrase: not a "first date" again
        for rule in GENERIC_RULES:
            for m in rule.pattern.finditer(text):
                used.append(m.span())
                snippet = _around(text, m.start(), m.end())
                if rule.relative or (rule.on_publication and not api_published):
                    col.add(rule.field, rule.basis, snippet, rule.rule_id, rejected=REJECT_RELATIVE)
                    continue
                if rule.on_publication:
                    col.add(rule.field, rule.basis, snippet, rule.rule_id, value=api_published)
                    continue
                if rule.basis == _EFF and _is_proviso(text, m.start()):
                    continue  # clause-level effective date: parse's job (07)
                found = first_date(m.group("date"), min_year=col.limits.min_year)
                if found is None:
                    continue
                col.add(rule.field, rule.basis, snippet, rule.rule_id, rule.pick, found=found)
                if found.reject == REJECT_MONTH_ONLY and rule.basis == _TXT:
                    col.label(4, found.raw)
        for m in KO_HEADER_RE.finditer(text):
            used.append(m.span())
            found = first_date(m.group("date"), min_year=col.limits.min_year)
            if found is None:
                continue
            snippet = m.group(0)
            col.add("published_at", _TXT, snippet, "ko_header", found=found)
            kind = m.group("kind")
            if "제정" in kind:
                col.add("enacted_date", _TXT, snippet, "ko_header", found=found)
            elif "개정" in kind:
                col.add("revised_date", _TXT, snippet, "ko_header", found=found)
            col.label(4, m.group("label"))
        has_published = any(c.field == "published_at" and c.basis == _TXT for c in col.items)
        if where == "head" and not has_published:
            _first_text_date(col, text, used)


def _first_text_date(col: _Collector, text: str, used: Sequence[tuple[int, int]]) -> None:
    """Basis 4 without a label: the first date of the body head that no phrase read, as the
    document (cover) date. A month-only cover date becomes the version label (10.5)."""
    free = [
        f
        for f in find_dates(text, min_year=col.limits.min_year)
        if not any(a <= f.start and f.end <= b for a, b in used)
    ]
    first = next((f for f in free if f.value is not None), free[0] if free else None)
    if first is None:
        return
    snippet = _around(text, first.start, first.end)
    col.add("published_at", _TXT, snippet, FIRST_DATE_RULE, found=first)
    if first.reject == REJECT_MONTH_ONLY:
        col.label(5, first.raw)


def _from_file_name(col: _Collector, file_name: str) -> None:
    founds = find_dates(file_name, min_year=col.limits.min_year, file_name=True)
    if founds:
        col.add("published_at", DateBasis.FILE_NAME.value, file_name, "file_name", found=founds[0])


# --- site rules (date_rules.fields, 10.4) ------------------------------------------------------

_WHERE_BASIS = {
    DateWhere.API.value: DateBasis.API_FIELD.value,
    DateWhere.PAGE.value: DateBasis.PAGE_FIELD.value,
    DateWhere.TEXT.value: DateBasis.TEXT.value,
    DateWhere.FILE_NAME.value: DateBasis.FILE_NAME.value,
}


def _compile(rule: Mapping[str, Any]) -> re.Pattern[str]:
    rx = str(rule.get("regex") or "")
    try:
        pattern = re.compile(rx)
    except re.error as e:
        raise ConfigError("date_rules regex does not compile: " + str(e), hint=rx[:200]) from e
    if "date" not in pattern.groupindex:
        raise ConfigError("date_rules regex needs the named group (?P<date>...)", hint=rx[:200])
    return pattern


def check_rules(date_rules: Optional[Mapping[str, Any]]) -> None:
    """Loader check of one `date_rules` block: what a rule needs is there, regexes compile with
    the group `date`, selectors stay in the supported subset. Raises ConfigError."""
    for rule in (date_rules or {}).get("fields") or []:
        where = rule.get("where")
        if where not in _WHERE_BASIS:
            raise ConfigError("date_rules rule has an unknown where", hint=str(rule)[:200])
        if where == DateWhere.API.value and not rule.get("field"):
            raise ConfigError("date_rules api rule needs a field", hint=str(rule)[:200])
        if where == DateWhere.PAGE.value:
            if not rule.get("selector"):
                raise ConfigError("date_rules page rule needs a selector", hint=str(rule)[:200])
            select("<p></p>", str(rule["selector"]))
        if where in (DateWhere.TEXT.value, DateWhere.FILE_NAME.value) or rule.get("regex"):
            _compile(rule)


def approved_site_rules(date_rules: Optional[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """The site rules that need approval and have it (`where` other than api, 10.4)."""
    rules = date_rules or {}
    if rules.get("approved") is not True:
        return []
    return [r for r in rules.get("fields") or [] if r.get("where") != DateWhere.API.value]


def _rule_pieces(
    col: _Collector,
    rule: Mapping[str, Any],
    page_html: Optional[str],
    texts: Sequence[tuple[str, str]],
    file_name: Optional[str],
) -> list[tuple[str, str]]:
    """(text holding the date, snippet) for a page / text / file_name rule."""
    pieces: list[tuple[str, str]] = []
    if rule["where"] == DateWhere.PAGE.value:
        label = str(rule.get("label") or "")
        for text in select(page_html or "", str(rule["selector"])):
            at = text.lower().find(label.lower()) if label else 0
            if at < 0:
                continue
            start = at + len(label)
            window = text[start : start + col.limits.label_window_chars] if label else text
            pieces.append((window, text[at:]))
        return pieces
    pattern = _compile(rule)
    sources = texts if rule["where"] == DateWhere.TEXT.value else [("file", file_name or "")]
    for _, text in sources:
        for m in pattern.finditer(text):
            pieces.append((m.group("date") or "", _around(text, m.start(), m.end())))
    return pieces


def _apply_rule(
    col: _Collector,
    rule: Mapping[str, Any],
    rule_id: str,
    *,
    api: Mapping[str, Any],
    page_html: Optional[str],
    texts: Sequence[tuple[str, str]],
    file_name: Optional[str],
) -> None:
    fld = str(rule["name"])
    basis = str(rule.get("basis") or _WHERE_BASIS[str(rule["where"])])
    pick = str(rule.get("pick") or DatePick.FIRST.value)
    rank = BASIS_RANK[basis]
    if rule["where"] == DateWhere.API.value:
        key = str(rule["field"])
        if api.get(key) in (None, ""):
            return
        if fld == "version_label":
            col.label(rank, str(api[key]))
            return
        value = _api_value(api[key], rule.get("format"))
        if value is not None:
            col.add(fld, basis, key + ": " + str(api[key]), rule_id, pick, value=value)
        return
    for text, snippet in _rule_pieces(col, rule, page_html, texts, file_name):
        if fld == "version_label":
            col.label(rank, text)
            continue
        found = first_date(text, min_year=col.limits.min_year)
        if found is not None:
            col.add(fld, basis, snippet, rule_id, pick, found=found)


# --- choose --------------------------------------------------------------------------------------


def _doc_date(cands: Iterable[_Cand]) -> Optional[str]:
    """The document date for the old-history check: the newest kept labelled published or
    revised date of the API, else of the body (the unlabelled first date does not count)."""
    kept = [c for c in cands if c.rejected is None and c.value and c.rule != FIRST_DATE_RULE]
    for basis in (DateBasis.API_FIELD.value, DateBasis.TEXT.value):
        values = [
            str(c.value)
            for c in kept
            if c.basis == basis and c.field in ("published_at", "revised_date")
        ]
        if values:
            return max(values)
    return None


def _pick(top: Sequence[_Cand]) -> tuple[_Cand, str]:
    picks = {c.pick for c in top}
    pick = picks.pop() if len(picks) == 1 else DatePick.FIRST.value
    if pick == DatePick.LATEST.value:
        return max(top, key=lambda c: (str(c.value), -c.order)), pick
    if pick == DatePick.EARLIEST.value:
        return min(top, key=lambda c: (str(c.value), c.order)), pick
    return min(top, key=lambda c: c.order), pick


def _choose(col: _Collector) -> tuple[dict[str, _Cand], bool]:
    """The chosen candidate per field and whether a date_conflict was seen (10.2 · 10.5)."""
    doc_date = _doc_date(col.items)
    for c in col.items:
        if doc_date and c.basis == _EFF and c.rejected is None and c.value and c.value < doc_date:
            c.rejected = REJECT_OLD_HISTORY
    chosen: dict[str, _Cand] = {}
    conflict = False
    for fld in (*DATE_FIELDS, "repealed_date"):
        kept = [c for c in col.items if c.field == fld and c.rejected is None and c.value]
        if not kept:
            continue
        best = min(BASIS_RANK[c.basis] for c in kept)
        top = [c for c in kept if BASIS_RANK[c.basis] == best]
        if any(c.rule != FIRST_DATE_RULE for c in top):
            top = [c for c in top if c.rule != FIRST_DATE_RULE]
        win, pick = _pick(top)
        values = sorted({str(c.value) for c in top})
        spread = (date.fromisoformat(values[-1]) - date.fromisoformat(values[0])).days
        # One rule that says which of several to take (latest / earliest) is not a conflict.
        declared = len({c.rule for c in top}) == 1 and pick != DatePick.FIRST.value
        if spread > col.limits.conflict_days and not declared:
            conflict = True
        for c in kept:
            if c is not win:
                c.rejected = REJECT_LOWER_RANK if BASIS_RANK[c.basis] > best else REJECT_NOT_PICKED
        chosen[fld] = win
    return chosen, conflict


def _version_basis(chosen: Mapping[str, _Cand]) -> str:
    """10.6: effective -> issue -> collection (`label` needs a date from the label: none yet)."""
    if "effective_date" in chosen:
        return VersionBasis.EFFECTIVE.value
    if "published_at" in chosen or "revised_date" in chosen:
        return VersionBasis.ISSUE.value
    return VersionBasis.COLLECTION.value


def identify_dates(
    source_cfg: Mapping[str, Any],
    doc_row: Mapping[str, Any],
    *,
    api_fields: Optional[Mapping[str, Any]],
    page_html: Optional[str],
    text_head: Optional[str],
    text_tail: Optional[str] = None,
    file_name: Optional[str],
    fetched_at: datetime,
    suspect_block: bool,
    limits: Optional[DateLimits] = None,
) -> DateResult:
    """Dates of one document (10.1). A missing date never raises: the row falls back to
    `collection` with `pattern_missing` (no approved site rule) or `collection_only` (approved
    site rules found nothing). A bad `date_rules` block raises ConfigError (the loader runs
    `check_rules` first). `limits` defaults to config/thresholds.yaml."""
    lim = limits or default_limits()
    floor = lim.confidence[DateBasis.COLLECTION.value]
    if suspect_block:  # a blocked page: no date is read (10.5)
        return DateResult(confidence=floor, check_needed=(CheckNeeded.CRAWL_SUSPECT.value,))
    if doc_row.get("kind") == Kind.LIST_PAGE.value:  # no single date for a list page (D-034)
        return DateResult(confidence=floor, check_needed=(CheckNeeded.LIST_PAGE.value,))
    today = (fetched_at.astimezone(KST) if fetched_at.tzinfo else fetched_at).date()
    col = _Collector(lim, today)
    api = dict(api_fields or {})
    texts = [(w, t) for w, t in (("head", text_head), ("tail", text_tail)) if t]
    published = _from_api(col, api)
    _from_text(col, texts, published)
    if file_name:
        _from_file_name(col, file_name)
    rules = dict(source_cfg.get("date_rules") or {})
    site_rules = approved_site_rules(rules)
    for i, rule in enumerate(rules.get("fields") or []):
        if rule.get("where") == DateWhere.API.value or rule in site_rules:
            _apply_rule(
                col,
                rule,
                "date_rules[" + str(i) + "]",
                api=api,
                page_html=page_html,
                texts=texts,
                file_name=file_name,
            )
    chosen, conflict = _choose(col)
    codes = [CheckNeeded.DATE_CONFLICT.value] if conflict else []
    rep = next((chosen[f] for f in REPRESENTATIVE_ORDER if f in chosen), None)
    if rep is None:
        missing = CheckNeeded.COLLECTION_ONLY if site_rules else CheckNeeded.PATTERN_MISSING
        codes.append(missing.value)
        basis, snippet = DateBasis.COLLECTION.value, ""
    else:
        basis, snippet = rep.basis, rep.snippet
    label = min(col.labels)[2] if col.labels else None
    value = {f: c.value for f, c in chosen.items()}
    return DateResult(
        enacted_date=value.get("enacted_date"),
        effective_date=value.get("effective_date"),
        revised_date=value.get("revised_date"),
        published_at=value.get("published_at"),
        version_label=label,
        repealed_date=value.get("repealed_date"),
        date_basis=basis,
        date_snippet=snippet,
        confidence=lim.confidence[basis],
        check_needed=tuple(codes),
        candidates=tuple(c.as_dict() for c in col.items),
        version_basis=_version_basis(chosen),
    )


def dates_sig(date_rules: Optional[Mapping[str, Any]]) -> str:
    """First 8 hex of sha256(DATES_VERSION + approved + fields) (06-collect-dates.md 7.2).

    A change of the module version or of the approved rules changes the signature; collect then
    recomputes the dates of stored versions from `raw/` without making a new version.
    """
    rules = dict(date_rules or {})
    payload = json.dumps(
        {
            "v": DATES_VERSION,
            "approved": bool(rules.get("approved", False)),
            "fields": rules.get("fields") or [],
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:8]


# --- explain CLI (10.1) --------------------------------------------------------------------------


# --- as_of of a question (09-retrieval-agent.md 1.3, D-056; P06) ------------------------------

AS_OF_SOURCES = ("request", "question", "memory", "default")
_AS_OF_RE = re.compile(r"^(?P<y>\d{4})(?:-(?P<m>\d{2})(?:-(?P<d>\d{2}))?)?$")
# A year in running text ("2020년엔", "in 2021"): the code guard of 1.3 asks the query node again.
_YEAR_RE = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")


@dataclass(frozen=True)
class AsOf:
    """The applied `as_of` (`YYYY-MM-DD`) and where it came from (`meta.as_of_source`)."""

    as_of: str
    source: str


def today_kst(now: Optional[datetime] = None) -> date:
    """Today in Asia/Seoul (the `today` of every agent prompt and the default `as_of`)."""
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(KST).date()


def complete_as_of(value: str, today: date) -> Optional[date]:
    """`YYYY` / `YYYY-MM` / `YYYY-MM-DD` -> a date (1.3): a year -> 12-31, a month -> its last day,
    a result after today -> today, a future year -> the first day of that year (or month). A full
    date is taken as written (future dates are scheduled versions). None when not a date."""
    m = _AS_OF_RE.match(value.strip()) if isinstance(value, str) else None
    if m is None:
        return None
    year = int(m.group("y"))
    try:
        if m.group("d"):
            return date(year, int(m.group("m")), int(m.group("d")))
        if m.group("m"):
            month = int(m.group("m"))
            first = date(year, month, 1)  # ValueError for month 13
            if year > today.year:
                return first
            nxt = date(year + (month == 12), month % 12 + 1, 1)
            return min(nxt - timedelta(days=1), today)
        if year > today.year:
            return date(year, 1, 1)
        return min(date(year, 12, 31), today)
    except ValueError:
        return None


def resolve_as_of(
    request_as_of: Optional[str],
    question_as_of: Optional[str],
    memory_as_of: Optional[str] = None,
    *,
    today: date,
) -> AsOf:
    """request > question > memory ([2nd phase] Q14) > default (today, Asia/Seoul) (D-056).

    The request value must be a full `YYYY-MM-DD` (the web checks it); question and memory values
    may be partial. A value that is not a date is skipped, never guessed.
    """
    if request_as_of:
        full = complete_as_of(request_as_of, today)
        if full is not None and len(request_as_of.strip()) == 10:
            return AsOf(full.isoformat(), "request")
    for value, source in ((question_as_of, "question"), (memory_as_of, "memory")):
        if value:
            got = complete_as_of(value, today)
            if got is not None:
                return AsOf(got.isoformat(), source)
    return AsOf(today.isoformat(), "default")


def has_date_expression(text: str) -> bool:
    """True when a question names a year or a date (the as_of code guard of 1.3)."""
    return bool(_YEAR_RE.search(text) or DATE_RE.search(text))


def _inside(path: str, root: Path) -> Path:
    """`path` resolved; it must be inside the working folder (AGENTS.md 2)."""
    full = (root / path).resolve()
    if full != root and root not in full.parents:
        raise ForbiddenError("path is outside the working folder: " + path)
    return full


def source_row(sources_file: Path, source: str) -> dict[str, Any]:
    """The `sources[]` row of `source` (no schema check: explain is a local reading aid)."""
    import yaml

    data = yaml.safe_load(sources_file.read_text(encoding="utf-8")) or {}
    for row in data.get("sources") or []:
        if row.get("source") == source:
            return dict(row)
    raise ConfigError("source not in " + sources_file.name + ": " + source)


def explain_rows(result: DateResult) -> Iterator[str]:
    """Tab-separated lines: every candidate with why it was dropped, then the chosen values."""
    yield "field\tvalue\tbasis\trejected\trule\tsnippet"
    for c in result.candidates:
        cells = (c["field"], c["value"] or "-", c["basis"], c["rejected"] or "CHOSEN", c["rule"])
        yield "\t".join(str(x) for x in cells) + "\t" + str(c["snippet"])[:80]
    yield ""
    for key, value in result.date_fields().items():
        yield key + "\t" + (value or "-")
    yield "date_basis\t" + result.date_basis
    yield "date_snippet\t" + (result.date_snippet or "-")
    yield "confidence\t" + format(result.confidence, ".2f")
    yield "version_basis\t" + result.version_basis
    yield "check_needed\t" + (",".join(result.check_needed) or "-")


def main(argv: Optional[Sequence[str]] = None, *, root: Optional[Path] = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m rqa_common.dates")
    sub = parser.add_subparsers(dest="cmd", required=True)
    ex = sub.add_parser("explain", help="every candidate, why it was dropped, the chosen values")
    ex.add_argument("--source", required=True, help="source code in sources.yaml (e.g. EMA)")
    ex.add_argument("--page", help="saved page HTML")
    ex.add_argument("--text", help="extracted body text (UTF-8)")
    ex.add_argument("--api", help="API fields JSON")
    ex.add_argument("--file-name", help="file name of the body")
    ex.add_argument("--fetched-at", help="ISO date-time of the fetch (default: now, UTC)")
    ex.add_argument("--sources", default="config/sources.yaml", help="sources file")
    ex.add_argument(
        "--preview-draft",
        action="store_true",
        help="run the source's date_rules as if approved (local preview; approves nothing)",
    )
    args = parser.parse_args(argv)
    base = (root or Path.cwd()).resolve()
    try:
        cfg = source_row(_inside(args.sources, base), args.source)
        if args.preview_draft and cfg.get("date_rules"):
            cfg["date_rules"] = {**cfg["date_rules"], "approved": True}
        check_rules(cfg.get("date_rules"))
        text = _inside(args.text, base).read_text(encoding="utf-8") if args.text else ""
        page = _inside(args.page, base).read_text(encoding="utf-8") if args.page else None
        api = json.loads(_inside(args.api, base).read_text(encoding="utf-8")) if args.api else None
        fetched = (
            datetime.fromisoformat(args.fetched_at)
            if args.fetched_at
            else datetime.now(timezone.utc)
        )
        lim = default_limits()
        head, tail = split_text(text, lim)
        result = identify_dates(
            cfg,
            {"kind": Kind.REGULATION.value},
            api_fields=api,
            page_html=page,
            text_head=head or None,
            text_tail=tail,
            file_name=args.file_name,
            fetched_at=fetched,
            suspect_block=False,
            limits=lim,
        )
    except (ConfigError, ForbiddenError, OSError, ValueError) as e:
        print("explain: " + str(e), file=sys.stderr)
        return 2
    if args.preview_draft:
        print("# draft preview: date_rules run as if approved (nothing is approved)")
    for line in explain_rows(result):
        print(line)
    return 0


if __name__ == "__main__":  # pragma: no cover - exercised through main()
    sys.exit(main())

"""Enum values (the single source of value lists, str Enum).

Values are the contract values of agent-docs/design/04-data-model.md 8 and 05-contracts.md 3~8.
contracts/*.schema.json lists the same values; tests/unit/contracts compares them.
Adding a value is a MINOR change; removing or renaming one is MAJOR (05-contracts.md 11).
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import Enum


class _StrEnum(str, Enum):
    """str Enum for Python 3.9 (no enum.StrEnum)."""

    def __str__(self) -> str:
        return str(self.value)


# --- received 02 4.8 list ---------------------------------------------------------------------


class Agency(_StrEnum):
    """`source` / `agency` code (04-data-model.md 7.1 · 8)."""

    LAW = "LAW"
    MFDS = "MFDS"
    FDA = "FDA"
    EMA = "EMA"
    ICH = "ICH"
    WHO = "WHO"
    EC = "EC"
    OTH_AU = "OTH-AU"
    OTH_CA = "OTH-CA"
    OTH_PH = "OTH-PH"
    OTH_SA = "OTH-SA"
    OTH_MX = "OTH-MX"
    OTH_MY = "OTH-MY"
    OTH_CN = "OTH-CN"
    OTH_ASEAN = "OTH-ASEAN"
    OTH_PICS = "OTH-PICS"


class DocStatus(_StrEnum):
    DRAFT = "draft"
    FINAL = "final"
    SUPERSEDED = "superseded"
    WITHDRAWN = "withdrawn"
    INVALID = "invalid"


class VersionBasis(_StrEnum):
    """Ranked: effective > issue > label > collection."""

    EFFECTIVE = "effective"
    ISSUE = "issue"
    LABEL = "label"
    COLLECTION = "collection"


class WindowState(_StrEnum):
    CLOSED = "closed"
    OPEN = "open"
    OPEN_NO_START = "open_no_start"
    DRAFT = "draft"
    CONFLICT = "conflict"
    SAME_DATE_REVIEW = "same_date_review"


class DateBasis(_StrEnum):
    """Ranked: api_field > text_effective > page_field > text > file_name > collection."""

    API_FIELD = "api_field"
    TEXT_EFFECTIVE = "text_effective"
    PAGE_FIELD = "page_field"
    TEXT = "text"
    FILE_NAME = "file_name"
    COLLECTION = "collection"


class CheckNeeded(_StrEnum):
    """One value per row; the empty string (no check needed) is not a member."""

    PATTERN_MISSING = "pattern_missing"
    CRAWL_SUSPECT = "crawl_suspect"
    COLLECTION_ONLY = "collection_only"
    DATE_CONFLICT = "date_conflict"
    SAME_DATE_REVIEW = "same_date_review"
    LIST_PAGE = "list_page"
    UNSURE = "unsure"


class RegistryStatus(_StrEnum):
    """Version item `status` in the registry (04-data-model.md 8.1)."""

    NEW = "NEW"
    UNCHANGED = "UNCHANGED"
    CHANGED = "CHANGED"
    REVISED = "REVISED"
    EDITORIAL = "EDITORIAL"
    REVIEW = "REVIEW"
    FAILED = "FAILED"
    QUARANTINED = "QUARANTINED"
    WITHDRAWN = "WITHDRAWN"


class CollectStatus(_StrEnum):
    """`row_status` = result CSV column 12 `status`."""

    NEW = "NEW"
    CHANGED = "CHANGED"
    UNCHANGED = "UNCHANGED"
    QUARANTINED = "QUARANTINED"
    BLOCKED = "BLOCKED"
    NOT_FOUND = "NOT_FOUND"
    ERROR = "ERROR"


class Kind(_StrEnum):
    """Document kind."""

    REGULATION = "regulation"
    LIST_PAGE = "list_page"
    NOT_A_REGULATION = "not_a_regulation"
    VERSION_OF = "version_of"


class Trust(_StrEnum):
    API_OFFICIAL = "api_official"
    WEB_OFFICIAL = "web_official"
    UNTRUSTED = "untrusted"


class CannotAnswerReason(_StrEnum):
    NO_EVIDENCE = "no_evidence"
    VERSION_NOT_FOUND = "version_not_found"
    OUT_OF_SCOPE = "out_of_scope"
    BUDGET_EXCEEDED = "budget_exceeded"
    GUARDRAIL = "guardrail"


class ErrorCode(_StrEnum):
    """The eight error codes (05-contracts.md 7.2). Fixed: no value is ever added."""

    INVALID = "INVALID"
    NOT_FOUND = "NOT_FOUND"
    UNAVAILABLE = "UNAVAILABLE"
    FORBIDDEN = "FORBIDDEN"
    BUDGET = "BUDGET"
    THROTTLED = "THROTTLED"
    QUOTA_EXCEEDED_DAILY = "QUOTA_EXCEEDED_DAILY"
    CONFIG_ERROR = "CONFIG_ERROR"


class ReviewKind(_StrEnum):
    """`review.item.kind` (04-data-model.md 4.3)."""

    PARSE_BELOW = "parse_below"
    RULES_MISMATCH = "rules_mismatch"
    FORMAT_CHANGED = "format_changed"
    TABLE_MISMATCH = "table_mismatch"
    EFFECTIVE_PARSE_FAIL = "effective_parse_fail"
    COLLECTION_BASIS = "collection_basis"
    TBOX_VIOLATION = "tbox_violation"
    WINDOW_CONFLICT = "window_conflict"
    SAME_LABEL_CHANGED = "same_label_changed"
    HUB_MAPPING_MISSING = "hub_mapping_missing"
    OCR_LOW_CONF = "ocr_low_conf"
    GUARDRAILS = "guardrails"
    ABOUT_REJECTED = "about_rejected"
    CHANGE_LOW_CONF = "change_low_conf"
    IMPACT = "impact"
    REVISION = "revision"


class ResultCode(_StrEnum):
    """Last state of a collect / ingest run (`RUN#{run_id}` / `META`)."""

    OK = "OK"
    COLLECT_FAILED = "COLLECT_FAILED"
    LOAD_HELD = "LOAD_HELD"
    LOAD_FAILED = "LOAD_FAILED"
    LOCKED = "LOCKED"


class ChangeType(_StrEnum):
    """`meta.clause_change.change_type` (04-data-model.md 8)."""

    MODIFIED = "modified"
    ADDED = "added"
    DELETED = "deleted"
    RENUMBERED = "renumbered"


# --- additions (value lists of contract fields that the received list did not name) ----------


class Trigger(_StrEnum):
    SCHEDULE = "schedule"
    MANUAL = "manual"
    BACKFILL = "backfill"
    REPROCESS = "reprocess"
    UPLOAD = "upload"
    EMAIL = "email"


class ManifestAction(_StrEnum):
    INGEST = "ingest"
    INVALIDATE = "invalidate"


class ManifestChangeType(_StrEnum):
    """manifest `items[].change_type`; UNCHANGED only with force_reprocess."""

    NEW = "NEW"
    CHANGED = "CHANGED"
    UNCHANGED = "UNCHANGED"


class BlockType(_StrEnum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    LIST_ITEM = "list_item"
    TABLE = "table"
    CAPTION = "caption"
    HEADER_FOOTER = "header_footer"


class BlockAdapter(_StrEnum):
    """blocks `src.adapter`; `html` is in 1.0 (05-contracts.md 3.2)."""

    API_XML = "api_xml"
    KORDOC = "kordoc"
    PDFPLUMBER = "pdfplumber"
    TEXTRACT = "textract"
    HTML = "html"


class ClauseMethod(_StrEnum):
    NUMBERED = "numbered"
    LAW_KR = "law_kr"
    LAW_CFR = "law_cfr"
    WEBPAGE = "webpage"
    TABLE_ROWS = "table_rows"
    WHOLE = "whole"
    BASELINE = "baseline"
    OUTLINE = "outline"  # 1.1 (Q06, D-074)
    PARTS_ONLY = "parts_only"  # 1.1 (Q06, D-074)


class KeyStability(_StrEnum):
    """clause_rules.yaml `key_stability` (D-048, P04)."""

    STABLE = "stable"
    POSITIONAL = "positional"


class NumberSequence(_StrEnum):
    """clause_rules.yaml style `sequence`: how the next number token is found (P04)."""

    DIGITS = "digits"
    KO_LETTERS = "ko_letters"
    LOWER_LETTERS = "lower_letters"
    UPPER_LETTERS = "upper_letters"  # clause_rules 1.1 (Q06 outline)
    ROMAN = "roman"  # clause_rules 1.1 (Q06 outline): I, II, III ...


class Lang(_StrEnum):
    KO = "ko"
    EN = "en"


class ReportVerdict(_StrEnum):
    OK = "ok"
    REVIEW = "review"


class QuestionType(_StrEnum):
    CLAUSE_SEARCH = "clause_search"
    REVISION_HISTORY = "revision_history"
    AGENCY_COMPARE = "agency_compare"
    IMPACT = "impact"
    OUT_OF_SCOPE = "out_of_scope"


class StageNode(_StrEnum):
    """SSE `stage.node`: five values, fixed (D-053)."""

    QUERY = "query"
    ROUTER = "router"
    EVALUATE = "evaluate"
    COMPOSE = "compose"
    VERIFY = "verify"


class StageStatus(_StrEnum):
    START = "start"
    DONE = "done"
    SKIP = "skip"


class AbortReason(_StrEnum):
    TIME_LIMIT = "time_limit"
    TOKEN_BUDGET = "token_budget"  # noqa: S105 - an abort reason, not a secret
    LLM_CALLS = "llm_calls"


class EnvelopeStatus(_StrEnum):
    OK = "ok"
    ERROR = "error"


class ScoreSource(_StrEnum):
    KB = "kb"
    RERANK = "rerank"


class SearchMatch(_StrEnum):
    """`search_clauses.items[].match` (Q11, D-060): how a non-KB channel found the item."""

    CODE = "code"


class StepChangeType(_StrEnum):
    """`revision_chain.steps[].change_type`: first + ChangeType + unchanged."""

    FIRST = "first"
    MODIFIED = "modified"
    ADDED = "added"
    DELETED = "deleted"
    RENUMBERED = "renumbered"
    UNCHANGED = "unchanged"


class ChangeClass(_StrEnum):
    SUBSTANTIVE = "substantive"
    EDITORIAL = "editorial"


class EdgeDirection(_StrEnum):
    """Direction of a graph step seen from the node asked about (Q13 graph tools)."""

    OUT = "out"
    IN = "in"


class AsOfSource(_StrEnum):
    """SSE `meta.as_of_source` (D-056): where the applied as_of came from, in priority order."""

    REQUEST = "request"
    QUESTION = "question"
    MEMORY = "memory"
    DEFAULT = "default"


class NoticeReason(_StrEnum):
    """`search_clauses.notices[].reason` (D-045)."""

    WITHDRAWN = "withdrawn"
    REPLACED = "replaced"


class PairMethod(_StrEnum):
    """`revision_chain.steps[].pair_method`: how the SUPERSEDES pair was made (first: null)."""

    RULE = "rule"
    SIMILARITY = "similarity"
    LLM = "llm"


class FetchRoute(_StrEnum):
    """Input CSV column `fetch` (called fetch_route in code, D-032)."""

    API_LAW = "api_law"
    API_ADMRUL = "api_admrul"
    HTTP = "http"
    HUB_MATCH = "hub_match"
    HUB_SEARCH = "hub_search"
    BROWSER = "browser"
    MANUAL = "manual"


class DocType(_StrEnum):
    REGULATION = "regulation"
    GUIDANCE = "guidance"
    GUIDELINE = "guideline"
    ANNEX = "annex"
    WEBPAGE = "webpage"


# --- collect (P02, 06-collect-dates.md 3 · 8, D-022) -------------------------------------------


class SourceFormat(_StrEnum):
    """`sources.yaml` `formats[]`: accepted version formats, first match wins (3.5)."""

    API = "api"
    HWPX = "hwpx"
    PDF = "pdf"
    HWP = "hwp"
    HTML = "html"
    XML = "xml"


class HashMode(_StrEnum):
    """`hash.mode`: `text` · `file` (phase 1), `rows` (Q02: sorted normalized lines)."""

    TEXT = "text"
    FILE = "file"
    ROWS = "rows"


class SameLabelPolicy(_StrEnum):
    """`same_label_policy` of sources.yaml (Q02, D-072). Q15 moves the default to `review`."""

    AUTO_R2 = "auto_r2"
    REVIEW = "review"


class Cycle(_StrEnum):
    """`cycle` of sources.yaml (Q04, 06-collect-dates.md 14.1): how often a scheduled run looks."""

    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class HashBasis(_StrEnum):
    """What `content_hash` was made from (7.1)."""

    TEXT = "text"
    FILE = "file"


class ApiKind(_StrEnum):
    """Law Open API kind (`ecfr` is a value only, D-103)."""

    LAW = "law"
    ADMRUL = "admrul"
    ECFR = "ecfr"


class DocRowStatus(_StrEnum):
    """`docs[].doc_status`: the document rows may say draft; the default is final (D-102)."""

    FINAL = "final"
    DRAFT = "draft"


class DateFieldName(_StrEnum):
    """`date_rules.fields[].name` (10.4)."""

    ENACTED_DATE = "enacted_date"
    EFFECTIVE_DATE = "effective_date"
    REVISED_DATE = "revised_date"
    PUBLISHED_AT = "published_at"
    VERSION_LABEL = "version_label"


class DateWhere(_StrEnum):
    API = "api"
    PAGE = "page"
    TEXT = "text"
    FILE_NAME = "file_name"


class DatePick(_StrEnum):
    FIRST = "first"
    LATEST = "latest"
    EARLIEST = "earliest"


class CollectorStage(_StrEnum):
    """`.meta.json` `collector.stage` (playwright Q03, harness Q05)."""

    API = "api"
    DOWNLOAD = "download"
    MANUAL = "manual"
    PLAYWRIGHT = "playwright"
    HARNESS = "harness"


# One `check_needed` value per row (D-038, 06-collect-dates.md 10.5): the first code of this order.
CHECK_NEEDED_PRIORITY: tuple[str, ...] = (
    CheckNeeded.CRAWL_SUSPECT.value,
    CheckNeeded.LIST_PAGE.value,
    CheckNeeded.DATE_CONFLICT.value,
    CheckNeeded.SAME_DATE_REVIEW.value,
    CheckNeeded.PATTERN_MISSING.value,
    CheckNeeded.COLLECTION_ONLY.value,
    CheckNeeded.UNSURE.value,
)


def pick_check_needed(codes: Iterable[str]) -> str:
    """The highest-priority code of `codes`, or "" for none (D-038).

    The full list goes to the registry attribute `check_codes`. An unknown code is a bug in the
    caller and raises InvalidError instead of being dropped.
    """
    from rqa_common.errors import InvalidError  # errors imports this module

    given = {str(c) for c in codes if str(c) != ""}
    unknown = sorted(given - set(CHECK_NEEDED_PRIORITY))
    if unknown:
        raise InvalidError("unknown check_needed code: " + ", ".join(unknown))
    for code in CHECK_NEEDED_PRIORITY:
        if code in given:
            return code
    return ""


def check_codes(codes: Iterable[str]) -> list[str]:
    """Codes without duplicates, in priority order (the value of `check_codes`)."""
    given = {str(c) for c in codes if str(c) != ""}
    pick_check_needed(given)  # same validation
    return [c for c in CHECK_NEEDED_PRIORITY if c in given]


def values(enum_cls: type[Enum]) -> frozenset[str]:
    """All values of a str Enum as plain strings."""
    return frozenset(str(member.value) for member in enum_cls)

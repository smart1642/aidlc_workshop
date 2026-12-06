"""Date identification: the P02 placeholder (06-collect-dates.md 6.3 · 10.1, D-102).

P03 (CL-03) replaces the body of `identify_dates` with the evidence ladder of 10.2 and keeps the
name and the signature. Until then every call returns empty date fields with
`date_basis = collection`, `check_needed = pattern_missing` and `version_basis = collection`.
`DATES_VERSION` here differs from the P03 value on purpose: the date signature `dates_sig`
changes, so the first run after P03 recomputes the dates of stored versions (7.2).

Collect (provisional) and parse (final) call the same function with the same inputs.
Python 3.9 syntax (Glue).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from rqa_common.enums import CheckNeeded, DateBasis, VersionBasis

DATES_VERSION = "p02-placeholder"
SNIPPET_MAX_CHARS = 300  # code points (D-035)
# Start value of the `collection` evidence (thresholds key dates.confidence.collection, P03).
COLLECTION_CONFIDENCE = 0.3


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
) -> DateResult:
    """P02 placeholder: no date is read; the row falls back to the collection date.

    A blocked page (`suspect_block`) gets `crawl_suspect` instead of a date code (10.5).
    """
    del source_cfg, doc_row, api_fields, page_html, text_head, text_tail, file_name, fetched_at
    if suspect_block:
        return DateResult(check_needed=(CheckNeeded.CRAWL_SUSPECT.value,))
    return DateResult(check_needed=(CheckNeeded.PATTERN_MISSING.value,))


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

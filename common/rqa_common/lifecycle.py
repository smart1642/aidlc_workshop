"""`doc_status` rules in one place (07-parse-ingest-kb.md 10, 08-graph.md 4.2, D-045 · D-099).

Every module that decides a `doc_status` value, or reads one as a condition, calls these
functions instead of comparing strings itself:

- a version (registry VER# item, `meta.clause`, sidecar, Clause / RegulationVersion node) is
  `final` or `draft`. A repealed document's versions stay `final`; the repeal only closes the
  window (`valid_to` = repeal date). `superseded` is reserved and never written (D-102).
- the document state (registry DOC / LATEST) is `withdrawn` when the current version carries a
  repeal date, else `final`; the Regulation node shows it as `props.lifecycle`.
- `invalid` marks `meta.clause` rows that disappeared after a re-parse (difference close, D-044).
"""

from __future__ import annotations

from typing import Optional

from rqa_common.enums import DocStatus
from rqa_common.errors import InvalidError

LIFECYCLE_ACTIVE = "active"
LIFECYCLE_WITHDRAWN = "withdrawn"
_LOADABLE = frozenset({DocStatus.FINAL.value, DocStatus.DRAFT.value})


def version_status(value: Optional[str]) -> str:
    """The `doc_status` of a version from the manifest / registry value.

    Empty -> `final` (the sources.yaml default). `withdrawn` and `superseded` on a version mean
    the document state leaked into the version: the version itself stays `final` (D-099).
    `invalid` stays `invalid` (not loadable). Anything else raises InvalidError.
    """
    if value in (None, "", DocStatus.FINAL.value):
        return DocStatus.FINAL.value
    if value in (DocStatus.WITHDRAWN.value, DocStatus.SUPERSEDED.value):
        return DocStatus.FINAL.value
    if value == DocStatus.DRAFT.value:
        return DocStatus.DRAFT.value
    if value == DocStatus.INVALID.value:
        return DocStatus.INVALID.value
    raise InvalidError("unknown doc_status: " + repr(value))


def is_loadable(status: Optional[str]) -> bool:
    """A version the load writes to meta.clause / kg / curated (`final` or `draft`)."""
    return status in _LOADABLE


def is_final(status: Optional[str]) -> bool:
    """A version that takes part in windows and SUPERSEDES pairs (drafts do not)."""
    return status == DocStatus.FINAL.value


def document_status(repealed_date: Optional[str]) -> str:
    """Registry DOC / LATEST `doc_status`: `withdrawn` when the current version is repealed."""
    return DocStatus.WITHDRAWN.value if repealed_date else DocStatus.FINAL.value


def lifecycle(repealed_date: Optional[str]) -> str:
    """Regulation node `props.lifecycle`: `withdrawn` or `active`."""
    return LIFECYCLE_WITHDRAWN if repealed_date else LIFECYCLE_ACTIVE


def closed_row_status() -> str:
    """`meta.clause.doc_status` of a row missing from the new list (difference close)."""
    return DocStatus.INVALID.value

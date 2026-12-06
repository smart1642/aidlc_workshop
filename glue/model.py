"""One document's load plan (07-parse-ingest-kb.md 9 step 2~4): facts, versions, windows.

`plan_document` is the start of every builder: it orders the loadable versions, computes the
version and clause windows once (glue/windows.py) and hands the same numbers to meta.clause,
kg and curated (10.2: "the same integer everywhere").
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Optional

from glue import windows as W
from rqa_common import ids, lifecycle
from rqa_common.errors import InvalidError


@dataclass(frozen=True)
class DocFacts:
    """Document facts from the manifest item (title / doc_type / lang / issuer, 06 6.1)."""

    source: str
    doc_id: str
    title: str = ""
    doc_type: str = "regulation"
    lang: Optional[str] = None
    issuer: Optional[str] = None
    source_keys: tuple[str, ...] = ()


@dataclass
class VersionDoc:
    """A loadable version: registry facts + its clauses.json."""

    registry_sk: str
    version_id: str
    version_basis: str
    doc_status: str
    file_sha: str
    parsed_prefix: str
    parser_version: str
    method: str
    clauses: list[dict[str, Any]]
    version_label: Optional[str] = None
    published_at: Optional[str] = None
    effective_at: Optional[str] = None
    repealed_date: Optional[str] = None
    trust: str = "web_official"
    source_url: Optional[str] = None

    def window_input(self) -> W.VersionIn:
        return W.VersionIn(
            version_id=self.version_id,
            version_basis=self.version_basis,
            doc_status=self.doc_status,
            effective_at=self.effective_at or None,
            published_at=self.published_at or None,
            repealed_date=self.repealed_date or None,
        )


@dataclass
class Plan:
    doc: DocFacts
    versions: list[VersionDoc]  # final versions oldest first, then drafts
    vwin: dict[str, W.VersionWindow]
    cwin: dict[tuple[str, str], W.ClauseWindow]
    by_id: dict[str, VersionDoc] = field(default_factory=dict)

    def finals(self) -> list[VersionDoc]:
        return [v for v in self.versions if lifecycle.is_final(v.doc_status)]

    def clauses(self) -> Iterator[tuple[VersionDoc, int, dict[str, Any]]]:
        """(version, position in clauses.json, clause) of every version in plan order."""
        for v in self.versions:
            for i, c in enumerate(v.clauses):
                yield v, i, c

    def clause_window(self, clause: Mapping[str, Any]) -> W.ClauseWindow:
        return self.cwin[(str(clause["clause_key"]), str(clause["version_id"]))]

    def repealed_date(self) -> Optional[str]:
        """The repeal date of the current final version (None when not repealed)."""
        finals = self.finals()
        return (finals[-1].repealed_date or None) if finals else None

    def current_final(self) -> Optional[VersionDoc]:
        finals = self.finals()
        return finals[-1] if finals else None


def _check_version(doc: DocFacts, v: VersionDoc) -> None:
    ids.check_version_id(v.version_id)
    if not lifecycle.is_loadable(v.doc_status):
        raise InvalidError("not a loadable version: " + v.version_id + " " + v.doc_status)
    for c in v.clauses:
        if c.get("version_id") != v.version_id or c.get("doc_id") != doc.doc_id:
            raise InvalidError(
                "clause " + str(c.get("clause_ver_id")) + " does not belong to " + v.version_id
            )
        if ids.make_clause_ver_id(str(c["clause_key"]), v.version_id) != c.get("clause_ver_id"):
            raise InvalidError("clause_ver_id mismatch: " + str(c.get("clause_ver_id")))


def plan_document(doc: DocFacts, versions: Sequence[VersionDoc]) -> Plan:
    """Order the versions and compute every window of one document."""
    ids.check("source", doc.source)
    ids.check("doc_id", doc.doc_id)
    for v in versions:
        _check_version(doc, v)
    vwin = W.version_windows([v.window_input() for v in versions])
    by_id = {v.version_id: v for v in versions}
    order = W.final_order(vwin)
    drafts = sorted(
        (v for v in versions if vwin[v.version_id].final_rank is None),
        key=lambda v: W.version_sort_key(v.version_id),
    )
    ordered = [by_id[vid] for vid in order] + drafts
    clause_in = [
        W.ClauseIn(
            clause_key=str(c["clause_key"]),
            version_id=v.version_id,
            effective_override=c.get("effective_override") or None,
        )
        for v in ordered
        for c in v.clauses
    ]
    cwin = W.clause_windows(vwin, clause_in)
    return Plan(doc=doc, versions=ordered, vwin=vwin, cwin=cwin, by_id=by_id)

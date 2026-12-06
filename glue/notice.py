"""Revision notice of one load run (07-parse-ingest-kb.md 17.3, 13-infra-security-ops.md 11, PI-15).

curated-build puts `notice` into summary.json; the state machine marks `notified_at` on the
targets (conditional: only once) and publishes the text to SNS `rqa-revision` after a
successful KB ingestion. The text follows the mail format of 13 11 (checked by
eval/notice_format.py, EV-14):

- only when a version of this run has a substantive change (`REVISED`, Q08 verdict);
  no notice for `trigger` backfill / reprocess or when every such version was notified before
- subject and first line start with ASCII; the first line carries the head
  `개정 N · 검토 N · 목록 N`; sections in the order 개정 -> 검토 필요 -> 목록 갱신
- body cut at `ingest.notice_max_chars` (a closing line says how many lines were left out)

Python 3.9 syntax.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Optional

from rqa_common.ports import Registry, Sql

REVISED = "REVISED"
QUIET_TRIGGERS = ("backfill", "reprocess")
SUBJECT_MAX = 100  # SNS email subject limit
SECTION_REVISED = "[개정]"
SECTION_REVIEW = "[검토 필요]"
SECTION_LIST = "[목록 갱신]"
CHANGES_SQL = (
    "SELECT clause_key, change_type, summary FROM meta.clause_change"
    " WHERE doc_id = :doc_id AND change_class = 'substantive'"
    " AND ((to_ver = :to_ver) OR (to_ver = '' AND from_ver = :from_ver))"
    " ORDER BY clause_key, change_type"
)
MAX_CHANGES_PER_VERSION = 20


@dataclass(frozen=True)
class NoticeLimits:
    body_max_chars: int = 6000
    summary_max_chars: int = 200


def head_line(run_id: str, n_revised: int, n_review: int, n_list: int) -> str:
    """First line: ASCII start, then the head `개정 N · 검토 N · 목록 N` (13 11)."""
    return (
        "RQA "
        + run_id
        + " | 개정 "
        + str(n_revised)
        + " · 검토 "
        + str(n_review)
        + " · 목록 "
        + str(n_list)
    )


def subject(run_id: str, n_revised: int) -> str:
    return ("[rqa] revision " + str(n_revised) + " - " + run_id)[:SUBJECT_MAX]


def _clean(text: Optional[str], limit: int) -> str:
    one = " ".join(str(text or "").split())
    return one if len(one) <= limit else one[: limit - 1] + "…"


MARK_ROOM = 24  # "… (생략 NNNN줄)" plus its newline


def cut(lines: Sequence[str], max_chars: int) -> str:
    """Join lines within `max_chars`: the first line always stays; when the rest does not fit,
    one closing line says how many lines were left out."""
    out: list[str] = []
    used = 0
    for i, line in enumerate(lines):
        need = len(line) + (1 if out else 0)
        last = i == len(lines) - 1
        if out and used + need > max_chars - (0 if last else MARK_ROOM):
            out.append("… (생략 " + str(len(lines) - i) + "줄)")
            break
        out.append(line)
        used += need
    return "\n".join(out)


def _revision_lines(r: Mapping[str, Any], sql: Sql, limits: NoticeLimits) -> list[str]:
    counts = r.get("revision_counts") or {}
    lines = [
        "- "
        + str(r["doc_id"])
        + " "
        + str(r.get("from_ver") or "?")
        + " -> "
        + str(r["version_id"])
        + " (실질 "
        + str(counts.get("substantive", 0))
        + ")"
    ]
    rows = sql.query(
        CHANGES_SQL,
        {"doc_id": r["doc_id"], "to_ver": r["version_id"], "from_ver": r.get("from_ver") or ""},
    )
    for row in list(rows)[:MAX_CHANGES_PER_VERSION]:
        lines.append(
            "  · "
            + str(row["clause_key"])
            + " "
            + str(row["change_type"])
            + ": "
            + _clean(row.get("summary"), limits.summary_max_chars)
        )
    if len(rows) > MAX_CHANGES_PER_VERSION:
        lines.append("  · … " + str(len(rows) - MAX_CHANGES_PER_VERSION) + "건 더")
    return lines


def build(
    *,
    run_id: str,
    trigger: str,
    revisions: Sequence[Mapping[str, Any]],
    loaded: Sequence[Mapping[str, Any]],
    review_kinds: Mapping[str, int],
    registry: Registry,
    sql: Sql,
    limits: NoticeLimits = NoticeLimits(),
) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    """(notice or None, reason when None). The notice = {subject, message, targets[{pk, sk}],
    counts}."""
    if trigger in QUIET_TRIGGERS:
        return None, "trigger_" + trigger
    revised = []
    for r in revisions:
        if r.get("status") != REVISED:
            continue
        pk = "DOC#" + str(r.get("source") or "") + "#" + str(r["doc_id"])
        item = registry.get(pk, str(r["registry_sk"])) or {}
        if item.get("notified_at"):
            continue
        revised.append((pk, r))
    if not revised:
        return None, "no_substantive_change"
    revised_sks = {str(r["registry_sk"]) for _, r in revised}
    listed = [x for x in loaded if str(x.get("sk")) not in revised_sks]
    n_review = sum(int(n) for n in review_kinds.values())
    head = head_line(run_id, len(revised), n_review, len(listed))
    rev_lines = [SECTION_REVISED]
    for _, r in revised:
        rev_lines += _revision_lines(r, sql, limits)
    review_lines = [SECTION_REVIEW]
    review_lines += ["- " + k + " " + str(n) for k, n in sorted(review_kinds.items())] or ["- 없음"]
    list_lines = [SECTION_LIST]
    list_lines += [
        "- " + str(x.get("pk", "")).split("#")[-1] + " " + str(x.get("sk")) for x in listed
    ]
    if not listed:
        list_lines.append("- 없음")
    # every section stays; the review and list sections get a share, the revisions the rest
    budget = limits.body_max_chars - len(head) - 6
    review_text = cut(review_lines, budget // 8)
    list_text = cut(list_lines, budget // 4)
    rev_text = cut(rev_lines, budget - len(review_text) - len(list_text))
    notice = {
        "subject": subject(run_id, len(revised)),
        "message": "\n\n".join([head, rev_text, review_text, list_text]),
        "targets": [{"pk": pk, "sk": str(r["registry_sk"])} for pk, r in revised],
        "counts": {"revised": len(revised), "review": n_review, "list": len(listed)},
    }
    return notice, None

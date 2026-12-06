"""Validity windows of versions and clauses (07-parse-ingest-kb.md 10, 08-graph.md 10, PI-06).

Half-open `valid_from <= as_of < valid_to`, YYYYMMDD integers, current end `VALID_TO_OPEN`.

- version start: effective date -> issue date -> the version date (`version_basis` label /
  effective / issue). The collection date is never a start: a `collection` version gets the
  sentinel `VALID_FROM_UNKNOWN` (D-043) and sorts by its `version_id` date (`order_from`).
- version end: the next `final` version's `order_from`; the last one is open, or closed at the
  repeal date when the document is repealed (D-099). Drafts take no part in the order.
- clause start: `effective_override` if any, else the version start. Clause end (GR-02): when the
  next final version has the same `clause_key`, the earliest `order_from` of that key in the run
  of later versions that keep it; otherwise the next version's `order_from`.

Pure functions only; the order is `(order_from, version date, .rN)`, never the arrival order.

[2nd phase] Q10 U1 (08-graph.md 10.1, KG-12, D-151) marks two final-version states after the
windows are computed (the windows themselves stay, so the invariants keep holding):
- `same_date_review`: two or more final versions share one `order_from` (same-day `.rN` files).
  Every one of them takes the state; `as_of` queries skip them.
- `conflict`: the date order and the version order disagree — a final version sorts before
  another by `order_from` while its version_id date (+ `.rN`) is later. Both take the state
  (it wins over `same_date_review`); the window is not used for `as_of` queries and a
  `window_conflict` review is raised (`window_reviews`).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Optional

from rqa_common import ids, lifecycle
from rqa_common.enums import VersionBasis, WindowState
from rqa_common.errors import InvalidError

VALID_TO_OPEN = ids.VALID_TO_OPEN
VALID_FROM_UNKNOWN = ids.VALID_FROM_UNKNOWN


@dataclass(frozen=True)
class VersionIn:
    """What the window rules read from one version (registry / Map A summary)."""

    version_id: str
    version_basis: str
    doc_status: str
    effective_at: Optional[str] = None
    published_at: Optional[str] = None
    repealed_date: Optional[str] = None


@dataclass(frozen=True)
class VersionWindow:
    version_id: str
    valid_from: int
    valid_to: int
    window_state: str
    valid_from_basis: Optional[str]  # None for the sentinel start (D-043)
    order_from: int
    final_rank: Optional[int]  # position among final versions (0 = oldest); None for drafts


@dataclass(frozen=True)
class ClauseIn:
    clause_key: str
    version_id: str
    effective_override: Optional[str] = None


@dataclass(frozen=True)
class ClauseWindow:
    valid_from: int
    valid_to: int
    order_from: int

    @property
    def empty(self) -> bool:
        """valid_to <= start: the clause never applies (effective_parse_fail review, 10.2)."""
        return self.valid_to <= self.order_from


def version_sort_key(version_id: str) -> tuple[int, int]:
    """`2026-01-01` -> (20260101, 1); `2026-01-01.r2` -> (20260101, 2) (`.r10` after `.r9`)."""
    ids.check_version_id(version_id)
    n = int(version_id.split(".r", 1)[1]) if ".r" in version_id else 1
    return int(version_id[:10].replace("-", "")), n


def _date(value: Optional[str]) -> Optional[int]:
    return ids.ymd_int(value) if value else None


def version_start(v: VersionIn) -> tuple[int, Optional[str]]:
    """(valid_from, valid_from_basis) of a final version; sentinel for `collection`."""
    effective = _date(v.effective_at)
    if effective is not None:
        return effective, VersionBasis.EFFECTIVE.value
    issued = _date(v.published_at)
    if issued is not None:
        return issued, VersionBasis.ISSUE.value
    if v.version_basis in (
        VersionBasis.EFFECTIVE.value,
        VersionBasis.ISSUE.value,
        VersionBasis.LABEL.value,
    ):
        return version_sort_key(v.version_id)[0], v.version_basis
    if v.version_basis == VersionBasis.COLLECTION.value:
        return VALID_FROM_UNKNOWN, None
    raise InvalidError("unknown version_basis: " + repr(v.version_basis))


def version_windows(versions: Sequence[VersionIn]) -> dict[str, VersionWindow]:
    """Windows of every final and draft version of one document, by version_id."""
    seen: set[str] = set()
    for v in versions:
        if v.version_id in seen:
            raise InvalidError("duplicate version_id in one document: " + v.version_id)
        seen.add(v.version_id)
    out: dict[str, VersionWindow] = {}
    finals = []
    for v in versions:
        if lifecycle.is_final(v.doc_status):
            start, basis = version_start(v)
            order_from = version_sort_key(v.version_id)[0] if start == VALID_FROM_UNKNOWN else start
            finals.append((order_from, version_sort_key(v.version_id), v, start, basis))
        elif v.doc_status == "draft":
            issued = _date(v.published_at)
            out[v.version_id] = VersionWindow(
                version_id=v.version_id,
                valid_from=issued if issued is not None else VALID_FROM_UNKNOWN,
                valid_to=VALID_TO_OPEN,
                window_state=WindowState.DRAFT.value,
                valid_from_basis=VersionBasis.ISSUE.value if issued is not None else None,
                order_from=issued if issued is not None else version_sort_key(v.version_id)[0],
                final_rank=None,
            )
        else:
            raise InvalidError("not a loadable version: " + v.version_id + " " + v.doc_status)
    finals.sort(key=lambda t: (t[0], t[1]))
    last = len(finals) - 1
    for rank, (order_from, _, v, start, basis) in enumerate(finals):
        if rank < last:
            end = finals[rank + 1][0]
            state = WindowState.CLOSED.value
        else:
            repealed = _date(v.repealed_date)
            end = repealed if repealed is not None else VALID_TO_OPEN
            if end != VALID_TO_OPEN:
                state = WindowState.CLOSED.value
            elif start == VALID_FROM_UNKNOWN:
                state = WindowState.OPEN_NO_START.value
            else:
                state = WindowState.OPEN.value
        out[v.version_id] = VersionWindow(
            version_id=v.version_id,
            valid_from=start,
            valid_to=end,
            window_state=state,
            valid_from_basis=basis,
            order_from=order_from,
            final_rank=rank,
        )
    return mark_review_states(out)


def _review_states(finals: Sequence[VersionWindow]) -> dict[str, str]:
    """version_id -> conflict / same_date_review among final windows in final order."""
    out: dict[str, str] = {}
    by_start: dict[int, list[str]] = {}
    for w in finals:
        by_start.setdefault(w.order_from, []).append(w.version_id)
    for group in by_start.values():
        if len(group) > 1:
            for vid in group:
                out[vid] = WindowState.SAME_DATE_REVIEW.value
    for i, a in enumerate(finals):
        for b in finals[i + 1 :]:
            if b.order_from > a.order_from and version_sort_key(a.version_id) > version_sort_key(
                b.version_id
            ):
                out[a.version_id] = WindowState.CONFLICT.value
                out[b.version_id] = WindowState.CONFLICT.value
    return out


def mark_review_states(windows: Mapping[str, VersionWindow]) -> dict[str, VersionWindow]:
    """The same windows with `conflict` / `same_date_review` states set (D-151)."""
    finals = sorted(
        (w for w in windows.values() if w.final_rank is not None), key=lambda w: w.final_rank or 0
    )
    states = _review_states(finals)
    return {
        vid: replace(w, window_state=states[vid]) if vid in states else w
        for vid, w in windows.items()
    }


def window_reviews(windows: Mapping[str, VersionWindow]) -> list[tuple[str, list[str]]]:
    """[(state, version_ids)] of the marked versions, for the `window_conflict` review line."""
    out = []
    for state in (WindowState.CONFLICT.value, WindowState.SAME_DATE_REVIEW.value):
        vids = sorted(
            (w.version_id for w in windows.values() if w.window_state == state),
            key=version_sort_key,
        )
        if vids:
            out.append((state, vids))
    return out


def final_order(windows: Mapping[str, VersionWindow]) -> list[str]:
    """version_ids of the final versions, oldest first."""
    ranked = [w for w in windows.values() if w.final_rank is not None]
    return [w.version_id for w in sorted(ranked, key=lambda w: w.final_rank or 0)]


def clause_windows(
    windows: Mapping[str, VersionWindow], clauses: Sequence[ClauseIn]
) -> dict[tuple[str, str], ClauseWindow]:
    """Windows of every clause, keyed by (clause_key, version_id)."""
    order = final_order(windows)
    by_version: dict[str, dict[str, ClauseIn]] = {}
    for c in clauses:
        if c.version_id not in windows:
            raise InvalidError("clause of an unknown version: " + c.clause_key + "@" + c.version_id)
        by_version.setdefault(c.version_id, {})[c.clause_key] = c

    def start(c: ClauseIn) -> tuple[int, int]:
        w = windows[c.version_id]
        override = _date(c.effective_override)
        valid_from = override if override is not None else w.valid_from
        order_from = w.order_from if valid_from == VALID_FROM_UNKNOWN else valid_from
        return valid_from, order_from

    out: dict[tuple[str, str], ClauseWindow] = {}
    for c in clauses:
        w = windows[c.version_id]
        valid_from, order_from = start(c)
        if w.final_rank is None:  # draft
            out[(c.clause_key, c.version_id)] = ClauseWindow(valid_from, VALID_TO_OPEN, order_from)
            continue
        rank = w.final_rank
        if rank == len(order) - 1:
            end = w.valid_to
        else:
            later = []
            for vid in order[rank + 1 :]:
                same = by_version.get(vid, {}).get(c.clause_key)
                if same is None:
                    break
                later.append(start(same)[1])
            end = min(later) if later else windows[order[rank + 1]].order_from
        out[(c.clause_key, c.version_id)] = ClauseWindow(valid_from, end, order_from)
    return out

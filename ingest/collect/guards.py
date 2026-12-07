"""Fake revision and block guards (06-collect-dates.md 14.2, Q02 · CL-12). Pure, no AWS.

The download step (pipeline.py) calls these one rule at a time:

1. shrink: the previous body had at least `collect.shrink_prev_min_chars` characters and the new
   one has less than `collect.shrink_ratio` of it -> BLOCKED(shrink) + crawl_suspect, no version.
   A changed format (the first run after it) is exempt.
2. revert: handled by core.judge + store.plan_write (a past VER with the same content hash).
3. same label: `same_label_policy` (auto_r2 · review, D-072).
4. host state: failures that count toward the streak of one host in one run.
5. robots_override: a document row exception (decided by a person, H-28).
6. hub matching: one link on a hub or search page found by document code or title.
7. size drop: a warning only (`size.drop_ratio`).

Review lines (`review.item` line shape, 04-data-model.md 4.2) are written by finalize to
`staging/crawl/run_id={run_id}/review.jsonl`.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin

from rqa_common.enums import SameLabelPolicy

from .core import R, html_links

# --- 1. shrink -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class ShrinkLimits:
    prev_min_chars: int = 2000
    ratio: float = 0.2

    @classmethod
    def from_thresholds(cls, t: Any) -> ShrinkLimits:
        return cls(
            prev_min_chars=t.get_int("collect.shrink_prev_min_chars"),
            ratio=t.get_float("collect.shrink_ratio"),
        )


def shrunk(
    prev: Mapping[str, Any] | None, new_chars: int, new_fmt: str | None, limits: ShrinkLimits
) -> bool:
    """New body text is less than `ratio` of a previous body of at least `prev_min_chars`.

    `prev` is the LATEST item (`text_chars`, `fmt`). No previous length, or a changed format
    (the first run after the change, 06 14.2 `content_verified`), never shrinks."""
    if not prev:
        return False
    prev_chars = prev.get("text_chars")
    if not isinstance(prev_chars, (int, float)) or prev_chars < limits.prev_min_chars:
        return False
    prev_fmt = prev.get("fmt")
    if prev_fmt and new_fmt and prev_fmt != new_fmt:
        return False
    return new_chars < prev_chars * limits.ratio


# --- 3. same label -------------------------------------------------------------------------------


def same_label_policy(cfg: Mapping[str, Any]) -> str:
    """defaults <- source row value (06 14.2, D-072). Default auto_r2."""
    value = str(cfg.get("same_label_policy") or SameLabelPolicy.AUTO_R2.value)
    return SameLabelPolicy(value).value


# --- 4. host state -------------------------------------------------------------------------------

COUNTED = frozenset(
    {R.BLOCK_PATTERN, R.SHRINK, "http_429", R.CONNECT_TIMEOUT, R.READ_TIMEOUT, R.DNS, R.TLS}
)
KEPT = frozenset({"http_403", R.HOST_SKIPPED})

STREAK_COUNT, STREAK_KEEP, STREAK_RESET = "count", "keep", "reset"


def streak_effect(reason: str) -> str:
    """How a result `reason` moves the failure streak of its host (06 14.2).

    Block pages, shrink, 429 and connection failures count; 403 and a skipped request leave the
    streak as it is; anything else (a success, 404, a file check failure) means the host answered
    and resets it."""
    if reason in COUNTED:
        return STREAK_COUNT
    if reason in KEPT:
        return STREAK_KEEP
    return STREAK_RESET


def host_pk(host: str) -> str:
    return "HOST#" + host


def next_state(
    state: Mapping[str, Any] | None, run_id: str, host: str, reason: str, now_iso: str
) -> dict[str, Any] | None:
    """The new HOST#{host}/STATE item after a result, or None when nothing changes."""
    effect = streak_effect(reason)
    same_run = bool(state) and state.get("run_id") == run_id  # type: ignore[union-attr]
    streak = int(state.get("streak") or 0) if same_run and state else 0
    if effect == STREAK_KEEP:
        return None
    if effect == STREAK_RESET:
        if not same_run or streak == 0:
            return None if same_run else _state(host, run_id, 0, "", now_iso)
        return _state(host, run_id, 0, "", now_iso)
    return _state(host, run_id, streak + 1, reason, now_iso)


def _state(host: str, run_id: str, streak: int, reason: str, now_iso: str) -> dict[str, Any]:
    return {
        "PK": host_pk(host),
        "SK": "STATE",
        "host": host,
        "run_id": run_id,
        "streak": streak,
        "last_failure_reason": reason,
        "updated_at": now_iso,
    }


def host_blocked(state: Mapping[str, Any] | None, run_id: str, limit: int) -> bool:
    """The host already failed `limit` times in a row in this run: skip the request."""
    return bool(state) and state.get("run_id") == run_id and int(state.get("streak") or 0) >= limit  # type: ignore[union-attr]


# --- 6. hub matching -----------------------------------------------------------------------------

_WS_RE = re.compile(r"\s+")


def _fold(text: str) -> str:
    return _WS_RE.sub(" ", text).strip().casefold()


def doc_code(title: str, code_pattern: str | None) -> str | None:
    """The document code found in the input title by `hub.code_pattern` (group `code` if any)."""
    if not code_pattern or not title:
        return None
    m = re.search(code_pattern, title)
    if m is None:
        return None
    code = m.groupdict().get("code") or m.group(0)
    return code.strip() or None


def _code_in(code: str, text: str) -> bool:
    """`code` in `text` as a whole token: `Q2(R2)` does not match `Q2(R2)A` or `EQ2(R2)`."""
    rx = r"(?<![0-9A-Za-z])" + re.escape(code) + r"(?![0-9A-Za-z])"
    return re.search(rx, text, re.IGNORECASE) is not None


def hub_candidates(html: str, base_url: str, *, code: str | None, title: str) -> list[str]:
    """Absolute URLs of the links whose text names the document (06 14.2 "문서 찾기").

    With a code: links whose text (or href) holds the code as a whole token. Without one: links
    whose folded text equals the folded title. Duplicates (the same URL twice) count once; the
    caller downloads only when exactly one is left and never builds a URL itself."""
    out: list[str] = []
    want = _fold(title)
    for href, text in html_links(html):
        if not href or href.startswith(("#", "javascript:", "mailto:")):
            continue
        if code:
            hit = _code_in(code, text) or _code_in(code, href)
        else:
            hit = bool(want) and _fold(text) == want
        url = urljoin(base_url, href)
        if hit and url not in out:
            out.append(url)
    return out


def file_id(url: str, pattern: str | None) -> str | None:
    """The agency file ID of an attachment URL (`hub.file_id_pattern`, group `id`)."""
    if not pattern:
        return None
    m = re.search(pattern, url)
    if m is None:
        return None
    value = m.groupdict().get("id")
    return value or None


def att_sk(fid: str) -> str:
    return "ATT#" + fid


# --- 7. size drop --------------------------------------------------------------------------------


def size_dropped(prev_bytes: Any, new_bytes: int, ratio: float) -> bool:
    """New file is smaller than `ratio` of the previous version's file (warning only)."""
    return (
        isinstance(prev_bytes, (int, float)) and prev_bytes > 0 and new_bytes < prev_bytes * ratio
    )


# --- review lines -------------------------------------------------------------------------------

SAME_LABEL_CHANGED = "same_label_changed"
HUB_MAPPING_MISSING = "hub_mapping_missing"


def review_line(
    *,
    kind: str,
    run_id: str,
    doc_id: str,
    reason: str,
    file_sha: str | None = None,
    version_id: str | None = None,
    source_url: str | None = None,
    evidence: str | None = None,
    payload: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """One `review.item` line (the shape of ingest/parse review lines; id stable per run)."""
    digest = hashlib.sha256(
        "|".join([run_id, doc_id, file_sha or "", kind, reason]).encode("utf-8")
    ).hexdigest()
    return {
        "id": "rv-" + digest[:24],
        "kind": kind,
        "doc_id": doc_id,
        "version_id": version_id,
        "clause_ver_id": None,
        "reason": reason,
        "evidence": evidence,
        "run_id": run_id,
        "source_url": source_url,
        "confidence": None,
        "impact": None,
        "payload": dict(payload or {}),
    }

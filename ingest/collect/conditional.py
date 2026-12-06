"""Conditional requests (06-collect-dates.md 14.1, Q04 · D-103).

The validators of the last body (`etag` · `last_modified`) go back as `If-None-Match` ·
`If-Modified-Since`; a 304 is `UNCHANGED(not_modified)` without a download. Where they come from:

- `regulation`: `LATEST` (the body of the latest version) — sent only to the URL that body came
  from (`LATEST.url`), so a validator never meets another file's URL;
- `list_page` · `not_a_regulation`: `DOC` (no version, the page itself = the item URL);
- `version_of` rows and `backfill` runs: never (their versions are compared by hash only, D-103).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from rqa_common.enums import Kind, Trigger

from .store import Store, doc_pk

PAGE_KINDS = frozenset({Kind.LIST_PAGE.value, Kind.NOT_A_REGULATION.value})


@dataclass(frozen=True)
class Conditional:
    url: str  # the request URL the validators belong to
    headers: dict[str, str] = field(default_factory=dict)
    linked: Mapping[str, Any] | None = None  # the VER item a 304 points to (regulation)

    def for_url(self, url: str) -> dict[str, str] | None:
        return dict(self.headers) if self.headers and url == self.url else None


def _headers(etag: Any, last_modified: Any) -> dict[str, str]:
    out = {}
    if etag:
        out["If-None-Match"] = str(etag)
    if last_modified:
        out["If-Modified-Since"] = str(last_modified)
    return out


def validators(store: Store, item: Mapping[str, Any], trigger: str) -> Conditional | None:
    """The conditional request of one document item, or None (no stored validator / not used)."""
    if trigger == Trigger.BACKFILL.value or item.get("api_kind"):
        return None
    kind = str(item.get("kind") or "")
    pk = doc_pk(str(item["source"]), str(item["doc_id"]))
    if kind == Kind.REGULATION.value:
        latest = store.registry.get(pk, "LATEST")
        if not latest or not latest.get("url") or not latest.get("ver_sk"):
            return None
        headers = _headers(latest.get("etag"), latest.get("last_modified"))
        if not headers:
            return None
        linked = store.registry.get(pk, str(latest["ver_sk"]))
        if linked is None:  # LATEST points nowhere: download and judge by hash
            return None
        return Conditional(str(latest["url"]), headers, linked)
    if kind in PAGE_KINDS:
        doc = store.registry.get(pk, "DOC")
        if not doc or not doc.get("last_file_sha"):
            return None
        headers = _headers(doc.get("etag"), doc.get("last_modified"))
        return Conditional(str(item["url"]), headers) if headers else None
    return None

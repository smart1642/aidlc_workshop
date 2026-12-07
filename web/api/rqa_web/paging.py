"""List rules of the phase-2 web API (11-web.md 10 "목록 응답", WB-09, D-169).

`?limit=50&cursor=` -> `{"items": [...], "next_cursor"}`. `limit` is 1..200 (default 50), newest
first, `next_cursor` null at the end. The cursor is opaque to the SPA: a URL-safe base64 of
`{"o": offset}` (the row offset of the next page in the same ordering). A cursor that does not
decode, or decodes to anything but a non-negative offset, is 400 INVALID `cursor`.

`Page.of(limit, cursor)` checks the two values; `Page.slice(rows)` pages a list that is already
ordered; SQL readers ask for `page.fetch` rows from `page.offset` and hand them to
`Page.result` (one extra row says whether a next page exists).
"""

from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from rqa_web.errors import invalid

LIMIT_DEFAULT = 50
LIMIT_MAX = 200
CURSOR_MAX_CHARS = 64


def encode_cursor(offset: int) -> str:
    raw = json.dumps({"o": offset}, separators=(",", ":")).encode("ascii")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(cursor: str | None) -> int:
    """Offset of `cursor` (0 for none). Anything else -> 400 INVALID `cursor`."""
    if cursor is None or cursor == "":
        return 0
    if len(cursor) > CURSOR_MAX_CHARS:
        raise invalid("cursor")
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
    except (binascii.Error, ValueError, UnicodeError) as e:
        raise invalid("cursor") from e
    offset = data.get("o") if isinstance(data, dict) else None
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise invalid("cursor")
    return offset


@dataclass(frozen=True)
class Page:
    limit: int
    offset: int

    @classmethod
    def of(cls, limit: int | None, cursor: str | None) -> Page:
        n = LIMIT_DEFAULT if limit is None else limit
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= LIMIT_MAX:
            raise invalid("limit")
        return cls(limit=n, offset=decode_cursor(cursor))

    @property
    def fetch(self) -> int:
        """Rows to read from `offset`: one more than the page shows."""
        return self.limit + 1

    def result(self, rows: Sequence[Any]) -> dict[str, Any]:
        """`rows` read from `offset` (up to `fetch`) -> the list response."""
        items = list(rows[: self.limit])
        more = len(rows) > self.limit
        return {
            "items": items,
            "next_cursor": encode_cursor(self.offset + self.limit) if more else None,
        }

    def slice(self, rows: Sequence[Any]) -> dict[str, Any]:
        """Page an in-memory list that is already in response order."""
        return self.result(list(rows[self.offset : self.offset + self.fetch]))

"""clause_key normalization (07-parse-ingest-kb.md 5, 04-data-model.md 7.2, D-095 · D-102).

Rules 1-4 live in clause_rules.yaml `normalize`; this module applies them in order:
1. circled digits ①~⑳ -> `{circled_prefix}1`~`20` (before NFKC, which would fold them to 1-20)
2. NFKC, spaces removed, then the `replace` regexes in order (`12조` -> `제12조`, `§211.68` ->
   `211.68`, `별지제3호서식` -> `서식3`)
3. a trailing `.` of a number token is dropped (`1.` -> `1`, `가.` -> `가`); `1)` `(가)` stay
4. Roman numerals and capital letters keep their case.
Rules 5-6 never rewrite: a segment outside the path alphabet, or a key seen twice in a version,
makes the version fail with review `parse_below` (rqa_common.ids is the only checker).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

from rqa_common import ids
from rqa_common.errors import InvalidError

from ..rules import Rules

CIRCLED = {chr(0x2460 + i): i + 1 for i in range(20)}  # ① .. ⑳
_WS_RE = re.compile(r"\s+")


def normalize_segment(raw: str, rules: Rules) -> str:
    """One path segment through rules 1-4 (no check; see make_key)."""
    text = "".join(
        rules.circled_prefix + str(CIRCLED[ch]) if ch in CIRCLED else ch for ch in raw.strip()
    )
    text = _WS_RE.sub("", unicodedata.normalize("NFKC", text))
    for rx, repl in rules.replace:
        text = rx.sub(repl, text)
    if rules.strip_trailing_dot and len(text) > 1 and text.endswith("."):
        text = text[:-1]
    return unicodedata.normalize("NFC", text)


def make_key(source: str, doc_id: str, segments: Sequence[str]) -> str:
    """`{source}/{doc_id}/{segments}` checked by rqa_common.ids (InvalidError otherwise)."""
    return ids.make_clause_key(source, doc_id, list(segments))


def key_error(source: str, doc_id: str, segments: Sequence[str]) -> str | None:
    """The reason a key would fail the ids check, or None."""
    try:
        make_key(source, doc_id, segments)
    except InvalidError as e:
        return e.message
    return None

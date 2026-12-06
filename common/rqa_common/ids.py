"""ID helpers and every ID regex, in one module (04-data-model.md 7, D-095).

Making, splitting and checking IDs happens here only. The reference vectors are
contracts/examples/ids.json. Graph node / edge IDs belong to kg/ids.py (no copy here).
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Sequence
from datetime import date, datetime, timezone
from re import Pattern
from typing import Optional, Union

from rqa_common.errors import InvalidError

# Date sentinels (05-contracts.md 1.1). Integers go to DB / KB metadata, strings to tool output.
CURRENT = 99991231
VALID_TO_OPEN = CURRENT
VALID_FROM_UNKNOWN = 10000101  # start date unknown (D-043)
VALID_FROM_TIMELESS = 0  # graph nodes without time: Agency, Topic, ExternalRef (D-080, D-102)
VALID_TO_OPEN_STR = "9999-12-31"
VALID_FROM_UNKNOWN_STR = "1000-01-01"

_AGENCY = r"(?:LAW|MFDS|FDA|EMA|ICH|WHO|EC|OTH-[A-Z]{2,5})"
SEGMENT_CHARS = r"[0-9A-Za-z가-힣.()-]"
MAX_PATH_SEGMENTS = 4
MAX_PATH_CHARS = 200

SOURCE_RE: Pattern[str] = re.compile(r"^" + _AGENCY + r"$")
DOC_ID_RE: Pattern[str] = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9-]{0,62}[A-Za-z0-9])?$")
SITE_CODE_RE: Pattern[str] = re.compile(r"^PUB-" + _AGENCY + r"-\d{3}$")
VERSION_ID_RE: Pattern[str] = re.compile(r"^\d{4}-\d{2}-\d{2}(\.r\d+)?$")
FILE_SHA_RE: Pattern[str] = re.compile(r"^[0-9a-f]{64}$")
CONTENT_HASH_RE = FILE_SHA_RE
TEXT_SHA_RE: Pattern[str] = re.compile(r"^sha256:[0-9a-f]{64}$")
RUN_ID_RE: Pattern[str] = re.compile(
    r"^(collect|ingest|eval|qa)-\d{4}-\d{2}-\d{2}(-([2-9]|[1-9]\d{1,2}))?$"
)
# Evaluation runs (12-eval.md 4.1, D-120): `eval-{qa|dates|parse}-{YYYYMMDDTHHMMSSZ}-{git_sha 7}`.
# `app.eval_run.run_id` and the eval/out/ file names only; not a manifest run_id.
EVAL_KINDS: tuple[str, ...] = ("qa", "dates", "parse")
EVAL_RUN_ID_RE: Pattern[str] = re.compile(r"^eval-(qa|dates|parse)-\d{8}T\d{6}Z-[0-9a-f]{7}$")
# The manifest contract accepts this wider pattern (received 04 1).
RUN_ID_CONTRACT_RE: Pattern[str] = re.compile(r"^[a-z]+-\d{4}-\d{2}-\d{2}(-\d+)?$")
PARSER_VERSION_RE: Pattern[str] = re.compile(
    r"^parse-\d+\.\d+\.\d+(\+[a-z][a-z0-9]*-[0-9A-Za-z.]+)*\+rules-[0-9a-f]{8}$"
)
SEGMENT_RE: Pattern[str] = re.compile(r"^" + SEGMENT_CHARS + r"+$")

_ID_PATTERNS = {
    "source": SOURCE_RE,
    "doc_id": DOC_ID_RE,
    "site_code": SITE_CODE_RE,
    "version_id": VERSION_ID_RE,
    "file_sha": FILE_SHA_RE,
    "content_hash": CONTENT_HASH_RE,
    "text_sha": TEXT_SHA_RE,
    "run_id": RUN_ID_RE,
    "parser_version": PARSER_VERSION_RE,
}


def _calendar_date(text: str) -> bool:
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def check(kind: str, value: str) -> str:
    """Check one ID of the given kind (ids.json keys). Returns it or raises InvalidError."""
    if kind == "clause_key":
        split_clause_key(value)
        return value
    if kind == "clause_ver_id":
        split_clause_ver_id(value)
        return value
    if kind == "version_id":
        return check_version_id(value)
    pattern = _ID_PATTERNS.get(kind)
    if pattern is None:
        raise InvalidError("unknown id kind: " + kind)
    if not isinstance(value, str) or not pattern.match(value):
        raise InvalidError("invalid " + kind + ": " + repr(value))
    return value


def is_valid(kind: str, value: str) -> bool:
    try:
        check(kind, value)
    except InvalidError:
        return False
    return True


def make_eval_run_id(kind: str, moment: datetime, git_sha: str) -> str:
    """`eval-{kind}-{UTC YYYYMMDDTHHMMSSZ}-{git_sha[:7]}` (D-120). A naive `moment` is UTC."""
    if kind not in EVAL_KINDS:
        raise InvalidError("eval kind must be one of " + ", ".join(EVAL_KINDS) + ": " + repr(kind))
    sha = (git_sha or "")[:7].lower()
    if not re.match(r"^[0-9a-f]{7}$", sha):
        raise InvalidError("git_sha must start with 7 hex characters: " + repr(git_sha))
    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
    return "eval-" + kind + "-" + moment.strftime("%Y%m%dT%H%M%SZ") + "-" + sha


def check_version_id(v: str) -> str:
    """`YYYY-MM-DD` or `YYYY-MM-DD.rN` with a real calendar date, else InvalidError."""
    if not isinstance(v, str) or not VERSION_ID_RE.match(v) or not _calendar_date(v[:10]):
        raise InvalidError("invalid version_id: " + repr(v), hint="YYYY-MM-DD or YYYY-MM-DD.rN")
    return v


def normalize_segment(segment: str) -> str:
    """NFKC to check, NFC to store (04-data-model.md 7.2)."""
    return unicodedata.normalize("NFC", unicodedata.normalize("NFKC", segment))


def _check_path(path: Sequence[str]) -> tuple[str, ...]:
    if isinstance(path, str) or not 1 <= len(path) <= MAX_PATH_SEGMENTS:
        raise InvalidError(
            "clause path must have 1 to " + str(MAX_PATH_SEGMENTS) + " segments: " + repr(path)
        )
    out = []
    for segment in path:
        if not isinstance(segment, str) or not SEGMENT_RE.match(segment):
            raise InvalidError("invalid clause path segment: " + repr(segment))
        if normalize_segment(segment) != segment:
            raise InvalidError("clause path segment is not NFKC/NFC normalized: " + repr(segment))
        out.append(segment)
    if len("/".join(out)) > MAX_PATH_CHARS:
        raise InvalidError("clause path longer than " + str(MAX_PATH_CHARS) + " characters")
    return tuple(out)


def make_clause_key(source: str, doc_id: str, path: Sequence[str]) -> str:
    """`{source}/{doc_id}/{segment}(/{segment}){0,3}`."""
    check("source", source)
    check("doc_id", doc_id)
    return source + "/" + doc_id + "/" + "/".join(_check_path(path))


def split_clause_key(clause_key: str) -> tuple[str, str, tuple[str, ...]]:
    """Inverse of make_clause_key: (source, doc_id, path)."""
    if not isinstance(clause_key, str):
        raise InvalidError("clause_key must be a string")
    parts = clause_key.split("/")
    if len(parts) < 3:
        raise InvalidError("invalid clause_key: " + repr(clause_key))
    source, doc_id, path = parts[0], parts[1], tuple(parts[2:])
    if make_clause_key(source, doc_id, path) != clause_key:  # pragma: no cover - defensive
        raise InvalidError("invalid clause_key: " + repr(clause_key))
    return source, doc_id, path


def make_clause_ver_id(clause_key: str, version_id: str) -> str:
    """`{clause_key}@{version_id}`."""
    split_clause_key(clause_key)
    return clause_key + "@" + check_version_id(version_id)


def split_clause_ver_id(cvid: str) -> tuple[str, str]:
    """Split at the last `@`: (clause_key, version_id)."""
    if not isinstance(cvid, str) or "@" not in cvid:
        raise InvalidError("invalid clause_ver_id: " + repr(cvid))
    clause_key, version_id = cvid.rsplit("@", 1)
    split_clause_key(clause_key)
    check_version_id(version_id)
    return clause_key, version_id


_TAG_ATTRS_RE = re.compile(r"<\s*(/?)\s*([A-Za-z][A-Za-z0-9]*)\b[^>]*?(/?)\s*>")
_SPACES_RE = re.compile(r"[ \t\f\v\u00a0\u3000]+")


def normalize_text(text: str, tables: Sequence[str] = ()) -> str:
    """Normalized body for text_sha (07-parse-ingest-kb.md 5).

    NFC -> line ends to LF -> trailing spaces per line removed -> runs of spaces to one ->
    strip; then each table as HTML without tag attributes, joined with LF.
    """
    body = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    lines = [_SPACES_RE.sub(" ", line.rstrip()) for line in body.split("\n")]
    parts = ["\n".join(lines).strip()]
    for table in tables:
        html = unicodedata.normalize("NFC", table)
        parts.append(_TAG_ATTRS_RE.sub(lambda m: "<" + m.group(1) + m.group(2).lower() + ">", html))
    return "\n".join(parts) if tables else parts[0]


def text_sha(text: str, *, tables: Sequence[str] = ()) -> str:
    """`sha256:` + hex of the normalized text (UTF-8); tables are part of the hash."""
    return "sha256:" + hashlib.sha256(normalize_text(text, tables).encode("utf-8")).hexdigest()


def file_sha(data: bytes) -> str:
    """sha256 hex of the file bytes (no prefix)."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise InvalidError("file_sha needs bytes")
    return hashlib.sha256(bytes(data)).hexdigest()


def safe_name(clause_ver_id: str) -> str:
    """Curated file stem: `/` -> `_` (reversible, the path alphabet has no `_`)."""
    split_clause_ver_id(clause_ver_id)
    return clause_ver_id.replace("/", "_")


def unsafe_name(stem: str) -> str:
    """Inverse of safe_name (without a `#p{n}` piece suffix)."""
    clause_ver_id = stem.replace("_", "/")
    split_clause_ver_id(clause_ver_id)
    return clause_ver_id


def ymd_int(d: Union[date, datetime, str, None]) -> Optional[int]:
    """`2026-03-01` (or a date) -> 20260301. None stays None. A `.rN` suffix is ignored."""
    if d is None:
        return None
    if isinstance(d, datetime):
        d = d.date()
    if isinstance(d, date):
        return d.year * 10000 + d.month * 100 + d.day
    if isinstance(d, str):
        text = d[:10]
        if re.match(r"^\d{4}-\d{2}-\d{2}$", text) and _calendar_date(text):
            return int(text.replace("-", ""))
    raise InvalidError("invalid date: " + repr(d), hint="YYYY-MM-DD")


def ymd_str(n: int) -> str:
    """20260301 -> `2026-03-01`. Sentinels map to their strings (99991231 -> 9999-12-31)."""
    if not isinstance(n, int) or isinstance(n, bool) or not 10000101 <= n <= 99991231:
        raise InvalidError("invalid YYYYMMDD integer: " + repr(n))
    text = f"{n // 10000:04d}-{n // 100 % 100:02d}-{n % 100:02d}"
    if not _calendar_date(text):
        raise InvalidError("invalid YYYYMMDD integer: " + repr(n))
    return text

"""Pure collect functions: no AWS, no network (06-collect-dates.md 3.5 · 5.2 · 6.3 · 7 · 8).

File checks (8.1), text extraction and content hash (7.1), judgement (7.2), version keys (8.3),
request spacing (5.2), HTTP status mapping (6.3), block patterns and the page -> body link step.
The download Lambda and manual_put.py call the same functions, so a file put by hand gets the
same sidecar and registry shape as a downloaded one.
"""

from __future__ import annotations

import io
import math
import re
import unicodedata
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit

from rqa_common.enums import CollectStatus, HashBasis, Kind, VersionBasis
from rqa_common.ids import file_sha as sha256_hex

HASH_NORM_VERSION = "n1"  # raise when normalization rules or extraction library locks change
KST = timezone(timedelta(hours=9))
VALID_FROM_UNKNOWN = 10000101
VALID_TO_OPEN = 99991231
VERSIONED_KINDS = frozenset({Kind.REGULATION.value, Kind.VERSION_OF.value})


class R:
    """`reason` values (06-collect-dates.md 7.4). Collect constants, not a contract enum."""

    MANUAL_REQUIRED = "manual_required"
    ROBOTS_DISALLOW = "robots_disallow"
    ROBOTS_UNREACHABLE = "robots_unreachable"
    CONNECT_TIMEOUT = "connect_timeout"
    BLOCK_PATTERN = "block_pattern"
    LINK_RULE_MISSING = "link_rule_missing"
    LINK_NOT_FOUND = "link_not_found"
    API_NO_MATCH = "api_no_match"
    MISSING_RESULT = "missing_result"
    READ_TIMEOUT = "read_timeout"
    DNS = "dns"
    TLS = "tls"
    API_AMBIGUOUS = "api_ambiguous"
    LAMBDA_ERROR = "lambda_error"
    DISCOVER_FAILED = "discover_failed"
    REGISTRY_CONFLICT = "registry_conflict"
    DOMAIN = "domain"
    SIGNATURE = "signature"
    HTML_DISGUISE = "html_disguise"
    SIZE = "size"
    UNREADABLE = "unreadable"
    ENCRYPTED = "encrypted"
    ZIP_BOMB = "zip_bomb"
    # [2차] Q02 (14.2)
    SHRINK = "shrink"
    REVERTED = "reverted"
    SAME_LABEL_HELD = "same_label_held"
    HOST_SKIPPED = "host_skipped"
    HUB_MAPPING_MISSING = "hub_mapping_missing"
    KNOWN_ATTACHMENT = "known_attachment"
    # [2차] Q04 (14.1): UNCHANGED without a download
    NOT_MODIFIED = "not_modified"  # 304 to a conditional request
    NOT_DUE = "not_due"  # the source's `cycle` has not come round (scheduled runs)
    DEFERRED = "deferred"  # over rate_limit.per_run_max: the next run fetches it
    # [2차] Q03 (14.3)
    BROWSER_ERROR = "browser_error"
    BROWSER_WAIT_TIMEOUT = "browser_wait_timeout"
    BROWSER_PAGE_TOO_LARGE = "browser_page_too_large"
    # [2차] Q05 (14.4)
    AI_ASSIST_FAILED = "ai_assist_failed"
    AI_ASSIST_BLOCKED = "ai_assist_blocked"


# --- formats (3.5) -----------------------------------------------------------------------------


@dataclass(frozen=True)
class FormatInfo:
    ext: str
    mime: str


FORMATS: dict[str, FormatInfo] = {
    "api": FormatInfo(".xml", "application/xml"),
    "xml": FormatInfo(".xml", "application/xml"),
    "hwpx": FormatInfo(".hwpx", "application/hwp+zip"),
    "pdf": FormatInfo(".pdf", "application/pdf"),
    "hwp": FormatInfo(".hwp", "application/x-hwp"),
    "html": FormatInfo(".html", "text/html"),
}
_HTML_HEAD_RE = re.compile(rb"<!doctype|<html", re.IGNORECASE)


def sniff_format(data: bytes, *, html_sniff_bytes: int = 1024) -> str | None:
    """Real format from the first bytes (3.5): xml · hwpx · pdf · hwp · html, else None."""
    head = data[:html_sniff_bytes].lstrip(b"\xef\xbb\xbf \t\r\n")
    if head.startswith(b"%PDF"):
        return "pdf"
    if head.startswith(b"PK\x03\x04"):
        return "hwpx"
    if head.startswith(b"\xd0\xcf\x11\xe0"):
        return "hwp"
    if head.startswith(b"<?xml") and not _HTML_HEAD_RE.search(head):
        return "xml"
    if _HTML_HEAD_RE.search(head):
        return "html"
    return None


def accepted_format(detected: str | None, formats: Sequence[str]) -> str | None:
    """The `formats` value the detected format counts as (`api` and `xml` are both XML)."""
    if detected is None:
        return None
    if detected == "xml":
        for name in formats:
            if name in ("api", "xml"):
                return name
        return None
    return detected if detected in formats else None


# --- text extraction (7.1) ---------------------------------------------------------------------

_SKIP_TAGS = frozenset({"script", "style", "nav", "header", "footer", "aside", "form", "noscript"})
_VOID = frozenset({"br", "hr", "img", "input", "meta", "link", "area", "base", "col", "wbr"})
_BLOCK = frozenset(
    {
        "p",
        "div",
        "br",
        "hr",
        "li",
        "tr",
        "td",
        "th",
        "table",
        "ul",
        "ol",
        "dl",
        "dt",
        "dd",
        "section",
        "article",
        "main",
        "body",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "pre",
        "blockquote",
        "header",
        "footer",
        "nav",
        "aside",
        "title",
    }
)


class _HtmlText(HTMLParser):
    """Visible text of <main>/<article> if present, else <body>; skips _SKIP_TAGS and comments."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.parts: dict[str, list[str]] = {"main": [], "body": [], "all": []}
        self.links: list[tuple[str, list[str]]] = []

    def _newline(self) -> None:
        for key in ("main", "body", "all"):
            self.parts[key].append("\n")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _BLOCK:
            self._newline()
        if tag == "a":
            href = dict(attrs).get("href") or ""
            self.links.append((href, []))
        if tag not in _VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in _BLOCK:
            self._newline()
        if tag in self.stack:
            while self.stack and self.stack.pop() != tag:
                pass

    def handle_data(self, data: str) -> None:
        if any(t in _SKIP_TAGS for t in self.stack):
            return
        if "a" in self.stack and self.links:
            self.links[-1][1].append(data)
        self.parts["all"].append(data)
        if "body" in self.stack:
            self.parts["body"].append(data)
        if "main" in self.stack or "article" in self.stack:
            self.parts["main"].append(data)

    def text(self) -> str:
        for key in ("main", "body", "all"):
            text = "".join(self.parts[key])
            if text.strip():
                return re.sub(r"[ \t]*\n[ \t\n]*", "\n", text).strip()
        return ""


_META_CHARSET_RE = re.compile(rb"<meta[^>]+charset=[\"']?([A-Za-z0-9_-]+)", re.IGNORECASE)


def decode_html(data: bytes, content_type: str | None = None) -> str:
    """Encoding: response header -> <meta> -> UTF-8 (7.1). Undecodable bytes are replaced."""
    candidates: list[str] = []
    m = re.search(r"charset=([A-Za-z0-9_-]+)", content_type or "", re.IGNORECASE)
    if m:
        candidates.append(m.group(1))
    m2 = _META_CHARSET_RE.search(data[:4096])
    if m2:
        candidates.append(m2.group(1).decode("ascii"))
    for enc in [*candidates, "utf-8"]:
        try:
            return data.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return data.decode("utf-8", errors="replace")


def html_text(html: str) -> str:
    parser = _HtmlText()
    parser.feed(html)
    parser.close()
    return parser.text()


def html_links(html: str) -> list[tuple[str, str]]:
    """(href, link text) of every <a>, in document order."""
    parser = _HtmlText()
    parser.feed(html)
    parser.close()
    return [(href, " ".join(t).strip()) for href, t in parser.links]


def xml_text(data: bytes) -> str:
    """Every text node in document order (API XML; the article elements are TODO(H-29))."""
    from defusedxml import ElementTree

    root = ElementTree.fromstring(data)
    return " ".join(t for t in root.itertext() if t.strip())


_SECTION_RE = re.compile(r"^Contents/section(\d+)\.xml$")


class ZipBombError(ValueError):
    pass


def hwpx_text(data: bytes, *, max_bytes: int) -> str:
    """Text nodes of Contents/section{n}.xml in numeric order. Total size over max_bytes fails."""
    from defusedxml import ElementTree

    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        infos = zf.infolist()
        if sum(i.file_size for i in infos) > max_bytes:
            raise ZipBombError("uncompressed size over unzip.max_bytes")
        sections = sorted(
            ((int(m.group(1)), i) for i in infos if (m := _SECTION_RE.match(i.filename))),
            key=lambda p: p[0],
        )
        if not sections:
            raise ValueError("no Contents/section*.xml")
        parts: list[str] = []
        for _, info in sections:
            root = ElementTree.fromstring(zf.read(info))
            parts.extend(t for t in root.itertext() if t.strip())
    return " ".join(parts)


@dataclass
class PdfInfo:
    pages: int
    page_chars: list[int]
    text: str


class EncryptedError(ValueError):
    pass


def pdf_info(data: bytes) -> PdfInfo:
    """Pages and per-page text with pdfplumber. Encrypted files raise EncryptedError."""
    import pdfplumber
    from pdfminer.pdfdocument import PDFEncryptionError, PDFPasswordIncorrect
    from pdfplumber.utils.exceptions import PdfminerException

    encrypted = (PDFPasswordIncorrect, PDFEncryptionError)
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            if getattr(pdf.doc, "encryption", None):
                raise EncryptedError("encrypted PDF")
            texts = [(page.extract_text() or "") for page in pdf.pages]
    except encrypted as e:
        raise EncryptedError(type(e).__name__) from None
    except PdfminerException as e:
        if e.args and isinstance(e.args[0], encrypted):
            raise EncryptedError(type(e.args[0]).__name__) from None
        raise
    return PdfInfo(
        pages=len(texts), page_chars=[len(t.strip()) for t in texts], text="\n".join(texts)
    )


def text_of(
    data: bytes, content_type: str | None = None, *, unzip_max_bytes: int = 209715200
) -> str | None:
    """Body text by the real format (7.1): pdf · hwpx · xml · html; None for hwp and unknown.

    Errors of the format libraries (EncryptedError, ZipBombError, parse errors) are raised."""
    detected = sniff_format(data)
    if detected == "pdf":
        return pdf_info(data).text
    if detected == "hwpx":
        return hwpx_text(data, max_bytes=unzip_max_bytes)
    if detected == "xml":
        return xml_text(data)
    if detected == "html":
        return html_text(decode_html(data, content_type))
    return None  # hwp (HWP5): content hash = file_sha in phase 1 (7.1)


# --- file checks (8.1) -------------------------------------------------------------------------


@dataclass
class FileCheck:
    ok: bool
    reason: str | None = None
    fmt: str | None = None  # the `formats` value (api/xml/hwpx/pdf/hwp/html)
    signature: str = "unknown"
    pages: int | None = None
    encrypted: bool | None = None
    scan_pages: int | None = None
    needs_ocr: bool = False
    text: str | None = None  # text for the content hash (None: hash the file)

    @property
    def ext(self) -> str:
        return FORMATS[self.fmt].ext if self.fmt else ".bin"

    @property
    def mime(self) -> str:
        return FORMATS[self.fmt].mime if self.fmt else "application/octet-stream"

    def checks(self) -> dict[str, Any]:
        """`checks` of the sidecar."""
        return {
            "signature": self.signature,
            "pages": self.pages,
            "encrypted": self.encrypted,
            "scan_pages": self.scan_pages,
        }


def check_file(
    data: bytes,
    *,
    formats: Sequence[str],
    content_type: str | None,
    size: Mapping[str, Sequence[int]],
    unzip_max_bytes: int,
    scan_min_chars: int,
    html_sniff_bytes: int = 1024,
) -> FileCheck:
    """8.1 in order: real format, HTML disguise, size, open/encryption, zip bomb, scan pages."""
    detected = sniff_format(data, html_sniff_bytes=html_sniff_bytes)
    signature = detected or "unknown"
    ctype = (content_type or "").split(";")[0].strip().lower()
    if "html" not in formats and (detected == "html" or ctype == "text/html"):
        return FileCheck(ok=False, reason=R.HTML_DISGUISE, signature=signature)
    fmt = accepted_format(detected, formats)
    if fmt is None:
        return FileCheck(ok=False, reason=R.SIGNATURE, signature=signature)
    bounds = size.get(fmt) or size.get(detected or "")
    if bounds and not (bounds[0] <= len(data) <= bounds[1]):
        return FileCheck(ok=False, reason=R.SIZE, fmt=fmt, signature=signature)
    result = FileCheck(ok=True, fmt=fmt, signature=signature)
    try:
        if detected == "pdf":
            info = pdf_info(data)
            result.pages, result.encrypted = info.pages, False
            result.scan_pages = sum(1 for n in info.page_chars if n < scan_min_chars)
            result.needs_ocr = result.scan_pages > 0
            result.text = info.text
            if info.pages == 0:
                return FileCheck(ok=False, reason=R.UNREADABLE, fmt=fmt, signature=signature)
        else:
            result.text = text_of(data, content_type, unzip_max_bytes=unzip_max_bytes)
    except EncryptedError:
        return FileCheck(ok=False, reason=R.ENCRYPTED, fmt=fmt, signature=signature, encrypted=True)
    except ZipBombError:
        return FileCheck(ok=False, reason=R.ZIP_BOMB, fmt=fmt, signature=signature)
    except Exception:
        return FileCheck(ok=False, reason=R.UNREADABLE, fmt=fmt, signature=signature)
    return result


# --- content hash (7.1) ------------------------------------------------------------------------

_WS_RE = re.compile(r"\s+")


def normalize_for_hash(text: str, strip_patterns: Iterable[str] = ()) -> str:
    """NFKC -> strip_patterns (re.MULTILINE) -> whitespace runs to one space -> strip."""
    out = unicodedata.normalize("NFKC", text)
    for pattern in strip_patterns:
        out = re.sub(pattern, "", out, flags=re.MULTILINE)
    return _WS_RE.sub(" ", out).strip()


def rows_for_hash(text: str, strip_patterns: Iterable[str] = ()) -> str:
    """`hash.mode: rows`: strip_patterns on the whole text, then each line normalized, empty
    lines dropped, sorted and joined with a line break."""
    out = unicodedata.normalize("NFKC", text)
    for pattern in strip_patterns:
        out = re.sub(pattern, "", out, flags=re.MULTILINE)
    lines = [_WS_RE.sub(" ", line).strip() for line in out.splitlines()]
    return "\n".join(sorted(line for line in lines if line))


def content_hash(
    data: bytes,
    text: str | None,
    *,
    mode: str = "text",
    strip_patterns: Iterable[str] = (),
    min_chars: int = 200,
    scanned: bool = False,
) -> tuple[str, str]:
    """(content_hash, hash_basis). `file` when mode=file, no text, a scan, or under min_chars.

    mode `rows` (table screens, 14.2): every line normalized on its own, empty lines dropped,
    lines sorted, so a reordered table hashes the same."""
    fsha = sha256_hex(data)
    if mode == "file" or text is None or scanned:
        return fsha, HashBasis.FILE.value
    norm = (
        rows_for_hash(text, strip_patterns)
        if mode == "rows"
        else (normalize_for_hash(text, strip_patterns))
    )
    if len(norm) < min_chars:
        return fsha, HashBasis.FILE.value
    return sha256_hex(norm.encode("utf-8")), HashBasis.TEXT.value


# --- judgement (7.2) ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Prior:
    """What collect read before judging (7.3 step 1)."""

    latest: Mapping[str, Any] | None = None  # LATEST item
    doc: Mapping[str, Any] | None = None  # DOC item
    versions: Sequence[Mapping[str, Any]] = ()  # VER# items of the same PK


def ver_hashes(versions: Iterable[Mapping[str, Any]]) -> set[str]:
    return {str(v.get("content_hash")) for v in versions if v.get("content_hash")}


@dataclass(frozen=True)
class Judgement:
    status: str  # NEW · CHANGED · UNCHANGED
    prev_content_hash: str | None
    same_version: Mapping[str, Any] | None = None  # the VER item an UNCHANGED row points to


def judge(kind: str, file_sha: str, chash: str, prior: Prior) -> Judgement:
    """Rows 5~7 of the table in 7.2 (rows 1~4 are decided before hashing)."""
    by_hash = {str(v.get("content_hash")): v for v in prior.versions if v.get("content_hash")}
    if kind == Kind.REGULATION.value:
        latest = prior.latest or {}
        prev = latest.get("content_hash")
        if latest and (latest.get("file_sha") == file_sha or prev == chash):
            same = by_hash.get(str(prev)) or {"SK": latest.get("ver_sk")}
            return Judgement(CollectStatus.UNCHANGED.value, prev, same)
        if chash in by_hash:
            return Judgement(CollectStatus.UNCHANGED.value, prev, by_hash[chash])
        if not latest and not by_hash:
            return Judgement(CollectStatus.NEW.value, None)
        return Judgement(CollectStatus.CHANGED.value, prev)
    if kind == Kind.VERSION_OF.value:  # past versions: only the versions of the parent PK
        if chash in by_hash:
            return Judgement(CollectStatus.UNCHANGED.value, chash, by_hash[chash])
        return Judgement(CollectStatus.NEW.value, None)
    doc = prior.doc or {}  # list_page · not_a_regulation: the DOC item only
    prev = doc.get("content_hash")
    if not prev and not doc.get("last_file_sha"):
        return Judgement(CollectStatus.NEW.value, None)
    if doc.get("last_file_sha") == file_sha or prev == chash:
        return Judgement(CollectStatus.UNCHANGED.value, prev)
    return Judgement(CollectStatus.CHANGED.value, prev)


# --- version keys (8.3, D-035) -----------------------------------------------------------------

_VID_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:\.r(\d+))?$")


def version_ord(version_id: str) -> int:
    """YYYYMMDD * 1000 + rN (no suffix = 1). `2024-08-01.r2` -> 20240801002."""
    m = _VID_RE.match(version_id)
    if not m:
        raise ValueError("bad version_id: " + repr(version_id))
    return int(m.group(1) + m.group(2) + m.group(3)) * 1000 + int(m.group(4) or 1)


def kst_date(moment: datetime) -> str:
    return moment.astimezone(KST).date().isoformat()


@dataclass(frozen=True)
class ProvisionalVersion:
    version_id: str
    version_basis: str
    version_label: str | None
    same_date: bool  # another hash already had this date -> .rN + same_date_review

    @property
    def ord(self) -> int:
        return version_ord(self.version_id)

    @property
    def valid_from(self) -> int:
        if self.version_basis == VersionBasis.COLLECTION.value:
            return VALID_FROM_UNKNOWN
        return int(self.version_id[:10].replace("-", ""))

    @property
    def date_int(self) -> int:
        return int(self.version_id[:10].replace("-", ""))


def provisional_version(
    dates: Mapping[str, Any],
    fetched_at: datetime,
    versions: Iterable[Mapping[str, Any]],
) -> ProvisionalVersion:
    """8.3 / 10.6: effective -> issue (published_at, revised_date) -> label -> collection (KST).

    A date already used by another content hash of the same PK gets `.r2`, `.r3`, ...
    """
    if dates.get("effective_date"):
        base, basis = str(dates["effective_date"]), VersionBasis.EFFECTIVE.value
    elif dates.get("published_at") or dates.get("revised_date"):
        base = str(dates.get("published_at") or dates.get("revised_date"))
        basis = VersionBasis.ISSUE.value
    elif dates.get("label_date"):
        base, basis = str(dates["label_date"]), VersionBasis.LABEL.value
    else:
        base, basis = kst_date(fetched_at), VersionBasis.COLLECTION.value
    used = [
        int(m.group(4) or 1)
        for v in versions
        if (m := _VID_RE.match(str(v.get("version_id", "")))) and str(v["version_id"])[:10] == base
    ]
    vid = base if not used else base + ".r" + str(max(used) + 1)
    return ProvisionalVersion(vid, basis, dates.get("version_label"), bool(used))


# --- spacing, HTTP, blocks, links, domains (5.2 · 6.3 · 9) -------------------------------------


def wait_seconds(
    min_interval_s: float, crawl_delay: float | None, *, cap: int = 60, skip: bool = False
) -> int:
    """wait_s = ceil(max(min_interval_s, Crawl-delay)), at most cap; 0 for a skipped item."""
    if skip:
        return 0
    return min(math.ceil(max(min_interval_s, crawl_delay or 0.0)), cap)


@dataclass(frozen=True)
class HttpOutcome:
    status: str | None  # None = go on (200)
    reason: str | None
    retry: bool = False


def http_outcome(code: int) -> HttpOutcome:
    """HTTP status -> result (6.3). 3xx is handled by the redirect loop before this."""
    if 200 <= code < 300:
        return HttpOutcome(None, None)
    reason = "http_" + str(code)
    if code in (401, 403, 429, 451):
        return HttpOutcome(CollectStatus.BLOCKED.value, reason)
    if code in (404, 410):
        return HttpOutcome(CollectStatus.NOT_FOUND.value, reason)
    if code >= 500:
        return HttpOutcome(CollectStatus.ERROR.value, reason, retry=True)
    return HttpOutcome(CollectStatus.ERROR.value, reason)


def block_match(
    final_url: str, body: bytes, patterns: Iterable[str], scan_bytes: int
) -> str | None:
    """First block pattern found in the final URL or the first scan_bytes (case ignored)."""
    head = body[:scan_bytes].decode("utf-8", errors="ignore").lower()
    url = final_url.lower()
    for pattern in patterns:
        p = pattern.lower()
        if p and (p in url or p in head):
            return pattern
    return None


def host_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def domain_allowed(url: str, allowed: Iterable[str]) -> bool:
    """http(s) URL whose host is exactly one of allowed_domains (no wildcard)."""
    parts = urlsplit(url)
    return parts.scheme in ("http", "https") and host_of(url) in {a.lower() for a in allowed}


def find_link(html: str, base_url: str, pattern: str) -> str | None:
    """First <a> whose href or link text matches the pattern, as an absolute URL (6.3 5b)."""
    rx = re.compile(pattern)
    for href, text in html_links(html):
        if href and (rx.search(href) or rx.search(text)):
            return urljoin(base_url, href)
    return None


_CD_RE = re.compile(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)\"?", re.IGNORECASE)


def file_name_of(content_disposition: str | None, final_url: str) -> str | None:
    """Content-Disposition file name, else the last segment of the final URL (10.2 basis 5)."""
    if content_disposition:
        m = _CD_RE.search(content_disposition)
        if m:
            return unquote(m.group(1)).strip() or None
    last = unquote(urlsplit(final_url).path.rsplit("/", 1)[-1])
    return last or None


def snippet(text: str, limit: int = 300) -> str:
    """Line breaks and space runs to one space, at most `limit` code points (D-035)."""
    return _WS_RE.sub(" ", text).strip()[:limit]


@dataclass
class Counts:
    """counts of the run summary (06 6.4)."""

    values: dict[str, int] = field(default_factory=dict)

    def add(self, status: str) -> None:
        key = status.lower()
        self.values[key] = self.values.get(key, 0) + 1

"""ingest/collect/core.py: checks, hashes, judgement, keys (06-collect-dates.md 3.5 · 7 · 8)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ingest.collect import core
from ingest.collect.core import Prior, R
from tests.unit.ingest.docs import LONG_EN, LONG_KO, make_hwpx, make_pdf, page

SIZE = {
    "pdf": [100, 10_000_000],
    "hwpx": [100, 10_000_000],
    "html": [50, 10_000_000],
    "api": [20, 10_000_000],
    "hwp": [10, 10_000_000],
}


def _check(
    data: bytes, formats: list[str], ctype: str | None = None, **kw: object
) -> core.FileCheck:
    args: dict = {"size": SIZE, "unzip_max_bytes": 1_000_000, "scan_min_chars": 10}
    args.update(kw)
    return core.check_file(data, formats=formats, content_type=ctype, **args)


# --- formats and file checks (3.5 · 8.1) --------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "fmt"),
    [
        (b"%PDF-1.7 ...", "pdf"),
        (b"PK\x03\x04rest", "hwpx"),
        (b"\xd0\xcf\x11\xe0rest", "hwp"),
        (b'<?xml version="1.0"?><a/>', "xml"),
        (b"\xef\xbb\xbf  <!DOCTYPE html><html>", "html"),
        (b"<HTML><body>x", "html"),
        (b"plain text", None),
    ],
)
def test_sniff_format(data: bytes, fmt: str | None) -> None:
    assert core.sniff_format(data) == fmt


def test_pdf_passes_and_reports_pages_and_scans() -> None:
    data = make_pdf([[LONG_EN[:80], LONG_EN[80:160]], ["x"]])
    result = _check(data, ["pdf"], "application/pdf")
    assert result.ok
    assert (result.fmt, result.ext, result.mime) == ("pdf", ".pdf", "application/pdf")
    assert result.pages == 2
    assert result.scan_pages == 1  # the page with "x" only
    assert result.needs_ocr is True
    assert "Introduction" in (result.text or "")
    assert result.checks() == {"signature": "pdf", "pages": 2, "encrypted": False, "scan_pages": 1}


@pytest.mark.parametrize(
    ("data", "formats", "ctype", "reason"),
    [
        (page("<p>error page</p>"), ["pdf"], "text/html", R.HTML_DISGUISE),
        (make_pdf([["x"]]), ["pdf"], "text/html; charset=utf-8", R.HTML_DISGUISE),
        (b"not a document at all", ["pdf"], "application/pdf", R.SIGNATURE),
        (make_hwpx(["x"]), ["pdf"], None, R.SIGNATURE),  # real format not in formats
        (b"%PDF-1.4 tiny", ["pdf"], None, R.SIZE),
        (b"%PDF-1.4\n" + b"0" * 200, ["pdf"], None, R.UNREADABLE),
        (make_pdf([["x"]], encrypt=True), ["pdf"], None, R.ENCRYPTED),
        (make_hwpx(["x"], padding=2_000_000), ["hwpx"], None, R.ZIP_BOMB),
        (b"PK\x03\x04" + b"0" * 200, ["hwpx"], None, R.UNREADABLE),
        (b'<?xml version="1.0"?><a><b>unclosed' + b" " * 50, ["api"], None, R.UNREADABLE),
    ],
)
def test_file_check_failures(
    data: bytes, formats: list[str], ctype: str | None, reason: str
) -> None:
    result = _check(data, formats, ctype)
    assert not result.ok
    assert result.reason == reason


def test_hwpx_xml_html_hwp_text() -> None:
    hwpx = _check(make_hwpx(["첫째", "둘째"]), ["hwpx"])  # zip stores them reversed
    assert hwpx.text == "첫째 둘째"  # numeric section order
    xml = _check('<?xml version="1.0"?><law><a>제1조</a><b> 목적 </b></law>'.encode(), ["api"])
    assert (xml.fmt, xml.ext, xml.text) == ("api", ".xml", "제1조  목적 ")
    html = _check(page("<article><p>본문</p></article><aside>옆</aside>"), ["html"])
    assert html.text is not None
    assert html.text.strip() == "본문"
    hwp = _check(b"\xd0\xcf\x11\xe0" + b"\0" * 64, ["hwp"])
    assert hwp.ok
    assert hwp.text is None  # phase 1: hash = file_sha


def test_html_text_body_fallback_and_encoding() -> None:
    html = (
        "<html><body><header>top</header><p>보이는 글</p><!-- 숨김 -->"
        "<noscript>n</noscript></body></html>"
    )
    assert core.html_text(html).strip() == "보이는 글"
    assert core.html_text("just text") == "just text"
    euc = "<html><head><meta charset='euc-kr'></head><body>한글</body></html>".encode("euc-kr")
    assert "한글" in core.decode_html(euc)
    assert "한글" in core.decode_html("한글".encode(), "text/html; charset=bogus")
    assert core.decode_html(b"\xff\xfe", "text/html; charset=utf-8") == "��"


# --- content hash (7.1, change goldens D-036) ---------------------------------------------------


def test_normalization_order() -> None:
    text = "\uff26\uff55\uff4c\uff4c\u3000width\n\nLast updated: 2024-01-01\n  body  "
    assert core.normalize_for_hash(text, [r"^Last updated:.*$"]) == "Full width body"


def test_content_hash_basis() -> None:
    data = b"%PDF fake bytes"
    fsha = core.sha256_hex(data)
    text = LONG_EN * 2
    chash, basis = core.content_hash(data, text)
    assert basis == "text"
    assert chash != fsha
    assert core.content_hash(data, "short") == (fsha, "file")
    assert core.content_hash(data, None) == (fsha, "file")
    assert core.content_hash(data, text, mode="file") == (fsha, "file")
    assert core.content_hash(data, text, scanned=True) == (fsha, "file")
    assert core.content_hash(data, text, min_chars=10_000) == (fsha, "file")


STRIP = [r"^Last updated:.*$", r"조회수\s*\d+"]


def _hash(body: str) -> str:
    text = core.html_text(page(body).decode())
    return core.content_hash(
        b"bytes differ each time " + body.encode(), text, strip_patterns=STRIP, min_chars=50
    )[0]


def test_golden_c06_last_updated_only_is_unchanged() -> None:
    a = _hash("<main><p>" + LONG_EN + "</p>\n<p>Last updated: 2023-05-01</p></main>")
    b = _hash("<main><p>" + LONG_EN + "</p>\n<p>Last updated: 2026-11-30</p></main>")
    assert a == b


def test_golden_c05_side_info_only_is_unchanged() -> None:
    a = _hash("<main><p>" + LONG_EN + "</p></main><aside>Related: 3 items</aside>")
    b = _hash(
        "<main><p>" + LONG_EN + "</p></main><aside>Related: 9 items</aside><nav>new menu</nav>"
    )
    assert a == b


@pytest.mark.parametrize(
    "change",
    [
        lambda t: t.replace("whole life cycle", "first ten years"),  # C02: body changed
        lambda t: t + " 4. New section added in this revision.",
    ],
)
def test_golden_c02_to_c04_body_change_is_a_new_hash(change: object) -> None:
    old = "<main><p>" + LONG_EN + "</p></main>"
    new = "<main><p>" + change(LONG_EN) + "</p></main>"  # type: ignore[operator]
    assert _hash(old) != _hash(new)


def test_golden_c03_c04_law_text_change() -> None:
    def h(data: bytes, text: str) -> str:
        return core.content_hash(data, text, strip_patterns=STRIP, min_chars=50)[0]

    old = h(b"a", LONG_KO + " 조회수 12")
    assert h(b"b", LONG_KO + " 조회수 99") == old  # view counter only
    new = h(b"c", LONG_KO.replace("보관하여야", "5년간 보관하여야"))
    assert old != new


# --- judgement (7.2) ----------------------------------------------------------------------------

LATEST = {"file_sha": "f1", "content_hash": "c1", "ver_sk": "VER#2026-01-01#c1"}
V1 = {"SK": "VER#2026-01-01#c1", "content_hash": "c1", "version_id": "2026-01-01"}
V0 = {"SK": "VER#2025-01-01#c0", "content_hash": "c0", "version_id": "2025-01-01"}


@pytest.mark.parametrize(
    ("kind", "fsha", "chash", "prior", "status"),
    [
        ("regulation", "f9", "c9", Prior(), "NEW"),
        ("regulation", "f1", "c9", Prior(latest=LATEST, versions=[V1]), "UNCHANGED"),
        ("regulation", "f9", "c1", Prior(latest=LATEST, versions=[V1]), "UNCHANGED"),
        ("regulation", "f9", "c0", Prior(latest=LATEST, versions=[V1, V0]), "UNCHANGED"),
        ("regulation", "f9", "c9", Prior(latest=LATEST, versions=[V1]), "CHANGED"),
        ("regulation", "f9", "c9", Prior(versions=[V0]), "CHANGED"),  # versions but no LATEST
        ("version_of", "f9", "c1", Prior(latest=LATEST, versions=[V1]), "UNCHANGED"),
        ("version_of", "f1", "c9", Prior(latest=LATEST, versions=[V1]), "NEW"),  # LATEST ignored
        ("list_page", "f9", "c9", Prior(), "NEW"),
        ("list_page", "f9", "c9", Prior(doc={"last_file_sha": "f9"}), "UNCHANGED"),
        ("list_page", "f8", "c9", Prior(doc={"content_hash": "c9"}), "UNCHANGED"),
        ("not_a_regulation", "f8", "c8", Prior(doc={"content_hash": "c9"}), "CHANGED"),
    ],
)
def test_judge(kind: str, fsha: str, chash: str, prior: Prior, status: str) -> None:
    assert core.judge(kind, fsha, chash, prior).status == status


def test_judge_points_unchanged_rows_to_the_version() -> None:
    j = core.judge("regulation", "f9", "c0", Prior(latest=LATEST, versions=[V1, V0]))
    assert j.same_version == V0
    assert j.prev_content_hash == "c1"
    j2 = core.judge("regulation", "f1", "zz", Prior(latest=LATEST))
    assert j2.same_version == {"SK": "VER#2026-01-01#c1"}


# --- version keys (8.3, D-035) ------------------------------------------------------------------


def test_version_ord() -> None:
    assert core.version_ord("2024-08-01") == 20240801001
    assert core.version_ord("2024-08-01.r2") == 20240801002
    assert core.version_ord("2024-08-01.r10") > core.version_ord("2024-08-01.r2")
    with pytest.raises(ValueError, match="bad version_id"):
        core.version_ord("2024-8-1")


FETCHED = datetime(2026, 12, 5, 16, 30, tzinfo=UTC)  # 2026-12-06 01:30 KST


def test_provisional_version_ladder_and_same_date_suffix() -> None:
    pv = core.provisional_version({}, FETCHED, [])
    assert (pv.version_id, pv.version_basis, pv.valid_from, pv.same_date) == (
        "2026-12-06",
        "collection",
        10000101,
        False,
    )
    eff = core.provisional_version({"effective_date": "2024-08-01"}, FETCHED, [])
    assert (eff.version_id, eff.version_basis, eff.valid_from) == (
        "2024-08-01",
        "effective",
        20240801,
    )
    assert (
        core.provisional_version({"published_at": "2024-01-02"}, FETCHED, []).version_basis
        == "issue"
    )
    assert (
        core.provisional_version(
            {"label_date": "2023-01-02", "version_label": "Rev.2"}, FETCHED, []
        ).version_label
        == "Rev.2"
    )
    same = core.provisional_version(
        {},
        FETCHED,
        [
            {"version_id": "2026-12-06"},
            {"version_id": "2026-12-06.r2"},
            {"version_id": "2026-12-05"},
        ],
    )
    assert (same.version_id, same.same_date, same.ord) == ("2026-12-06.r3", True, 20261206003)
    assert same.date_int == 20261206


# --- spacing, HTTP, blocks, links, domains -------------------------------------------------------


def test_wait_seconds() -> None:
    assert core.wait_seconds(0.4, None) == 1
    assert core.wait_seconds(0.4, 7.2) == 8
    assert core.wait_seconds(60, None) == 60
    assert core.wait_seconds(0.4, 600) == 60
    assert core.wait_seconds(60, None, skip=True) == 0


@pytest.mark.parametrize(
    ("code", "status", "reason", "retry"),
    [
        (200, None, None, False),
        (403, "BLOCKED", "http_403", False),
        (429, "BLOCKED", "http_429", False),
        (404, "NOT_FOUND", "http_404", False),
        (410, "NOT_FOUND", "http_410", False),
        (418, "ERROR", "http_418", False),
        (503, "ERROR", "http_503", True),
    ],
)
def test_http_outcome(code: int, status: str | None, reason: str | None, retry: bool) -> None:
    out = core.http_outcome(code)
    assert (out.status, out.reason, out.retry) == (status, reason, retry)


def test_block_match_url_and_head_only() -> None:
    pats = ["/sorry", "Abuse-Detection-Apology"]
    assert core.block_match("https://x.example/sorry/index", b"", pats, 4096) == "/sorry"
    assert core.block_match("https://x.example/a", b"<p>abuse-detection-apology</p>", pats, 4096)
    late = b"x" * 5000 + b"/sorry"
    assert core.block_match("https://x.example/a", late, pats, 4096) is None
    assert core.block_match("https://x.example/a", b"fine", [""], 4096) is None


def test_links_domains_file_names() -> None:
    html = page(
        '<a href="/about">About</a><a href="files/g.pdf">Guide</a>'
        '<a href="https://cdn.example.org/z">Download the Final Guidance</a>'
    ).decode()
    base = "https://www.example.org/docs/page"
    assert core.find_link(html, base, r"\.pdf$") == "https://www.example.org/docs/files/g.pdf"
    assert core.find_link(html, base, r"Final Guidance") == "https://cdn.example.org/z"
    assert core.find_link(html, base, r"\.docx$") is None
    allowed = ["www.example.org"]
    assert core.domain_allowed("https://WWW.example.org/a", allowed)
    assert not core.domain_allowed("https://evil.example.org/a", allowed)
    assert not core.domain_allowed("ftp://www.example.org/a", allowed)
    assert core.file_name_of('attachment; filename="rule_20240801.pdf"', "https://x/a") == (
        "rule_20240801.pdf"
    )
    assert core.file_name_of(
        "attachment; filename*=UTF-8''%EA%B3%A0%EC%8B%9C.pdf", "https://x/a"
    ) == ("고시.pdf")
    assert core.file_name_of(None, "https://x.example/f/%EA%B0%80.pdf?x=1") == "가.pdf"
    assert core.file_name_of(None, "https://x.example/") is None
    assert core.snippet("a\n\n b  c", 3) == "a b"


def test_counts() -> None:
    c = core.Counts()
    for s in ["NEW", "NEW", "BLOCKED"]:
        c.add(s)
    assert c.values == {"new": 2, "blocked": 1}

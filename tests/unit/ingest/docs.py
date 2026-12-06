"""Fake documents built in code (no binary fixtures; AGENTS.md 7, 15-test-strategy.md 8)."""

from __future__ import annotations

import io
import zipfile
from collections.abc import Sequence


def _esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(pages: Sequence[Sequence[str]], *, encrypt: bool = False) -> bytes:
    """A small valid PDF: one Helvetica text line per string, one page per inner list."""
    objs: list[bytes] = []
    n_pages = len(pages)
    font_no = 3 + 2 * n_pages
    kids = " ".join(str(3 + 2 * i) + " 0 R" for i in range(n_pages))
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(("<< /Type /Pages /Kids [" + kids + "] /Count " + str(n_pages) + " >>").encode())
    for i, lines in enumerate(pages):
        stream = (
            "BT /F1 11 Tf 72 760 Td 14 TL "
            + " ".join("(" + _esc(line) + ") Tj T*" for line in lines)
            + " ET"
        )
        page = (
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 "
            + str(font_no)
            + " 0 R >> >> /Contents "
            + str(4 + 2 * i)
            + " 0 R >>"
        )
        objs.append(page.encode())
        data = stream.encode("latin-1")
        objs.append(
            b"<< /Length " + str(len(data)).encode() + b" >>\nstream\n" + data + b"\nendstream"
        )
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    if encrypt:
        objs.append(
            b"<< /Filter /Standard /V 1 /R 2 /O <"
            + b"00" * 32
            + b"> /U <"
            + b"00" * 32
            + b"> /P -4 >>"
        )
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for no, body in enumerate(objs, start=1):
        offsets.append(out.tell())
        out.write(str(no).encode() + b" 0 obj\n" + body + b"\nendobj\n")
    xref = out.tell()
    out.write(b"xref\n0 " + str(len(objs) + 1).encode() + b"\n0000000000 65535 f \n")
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    trailer = b"<< /Size " + str(len(objs) + 1).encode() + b" /Root 1 0 R"
    if encrypt:
        trailer += b" /Encrypt " + str(len(objs)).encode() + b" 0 R /ID [<00> <00>]"
    out.write(b"trailer\n" + trailer + b" >>\nstartxref\n" + str(xref).encode() + b"\n%%EOF\n")
    return out.getvalue()


def make_hwpx(sections: Sequence[str], *, padding: int = 0) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("mimetype", "application/hwp+zip")
        for i, text in reversed(list(enumerate(sections))):  # stored out of order on purpose
            zf.writestr(
                "Contents/section" + str(i) + ".xml",
                '<?xml version="1.0"?><sec><p><t>' + text + "</t></p></sec>",
            )
        if padding:
            zf.writestr("BinData/pad.bin", b"\0" * padding)
    return buf.getvalue()


def page(body: str, *, title: str = "fake", extra_head: str = "") -> bytes:
    return (
        "<!DOCTYPE html><html><head><title>" + title + "</title>" + extra_head + "</head><body>"
        "<nav>menu home</nav>" + body + "<footer>footer text</footer></body></html>"
    ).encode()


LONG_KO = (
    "제1조(목적) 이 고시는 가짜 의약품 제조 기준을 정함을 목적으로 한다. "
    "제2조(정의) 이 고시에서 사용하는 용어의 뜻은 다음과 같다. "
    "제3조(적용 범위) 이 고시는 시험용 가짜 문서에만 적용한다. "
    "제4조(기록) 제조자는 모든 기록을 보관하여야 한다. "
)
LONG_EN = (
    "1. Introduction. This fake guideline describes the evaluation of an invented product. "
    "2. Scope. It applies to test fixtures only and has no legal effect anywhere. "
    "3. Requirements. Records shall be kept for the whole life cycle of the fake product. "
)

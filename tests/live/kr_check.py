"""Reachability check for Korean regulatory sites (one file, standard library only).

Runs on Windows / macOS / Linux with Python 3.9+, no install, no git checkout:

    python kr_check.py              # prints a table and writes kr_check_result.csv next to it

For each URL: robots.txt (same rule as the collector: `User-agent: rqa-collector` group, else
`*`; 4xx = no rules, 5xx/timeout = treat as blocked) -> one GET -> status, size, title,
document-link count. At least 3 s between requests to the same host. Nothing else is sent.
"""

from __future__ import annotations

import csv
import html
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit, urlunsplit

UA = "rqa-collector/0.0-research (+personal research probe)"
PRODUCT = "rqa-collector"
TIMEOUT = 20
GAP_S = 3.0
MAX_BYTES = 5 * 1024 * 1024

MFDS_SEARCH = (
    "https://www.mfds.go.kr/brd/m_1060/list.do?multi_itm_seq=0&board_id=data0011&seq="
    "&data_stts_gubun=C9999&srchTp=0&srchWord="
)
MFDS_NOTICE = "https://www.mfds.go.kr/brd/m_74/list.do?srchTp=0&srchWord="

# (id, what, url)
TARGETS = [
    ("LAW-HOME", "국가법령정보센터 첫 화면", "https://www.law.go.kr/"),
    ("LAW-PHARM", "약사법(기존 수집 대상)", "https://www.law.go.kr/법령/약사법"),
    (
        "LAW-GMP",
        "의약품 제조 및 품질관리에 관한 규정(기존)",
        "https://www.law.go.kr/행정규칙/의약품 제조 및 품질관리에 관한 규정",
    ),
    (
        "LAW-ATMP",
        "첨단재생바이오법(후보)",
        "https://www.law.go.kr/법령/첨단재생의료및첨단바이오의약품안전및지원에관한법률",
    ),
    (
        "LAW-CDMO",
        "CDMO 특별법(후보)",
        "https://www.law.go.kr/법령/바이오의약품위탁개발생산기업등의규제지원에관한특별법",
    ),
    ("LAW-KP", "대한민국약전(후보)", "https://www.law.go.kr/행정규칙/대한민국약전"),
    (
        "LAW-ATMP-DEC",
        "첨단재생바이오법 시행령(후보)",
        "https://www.law.go.kr/법령/첨단재생의료및첨단바이오의약품안전및지원에관한법률시행령",
    ),
    (
        "LAW-ATMP-RULE",
        "첨단바이오의약품 안전 및 지원에 관한 규칙(후보, 이름 고침)",
        "https://www.law.go.kr/법령/첨단바이오의약품안전및지원에관한규칙",
    ),
    (
        "LAW-REGEN-RULE",
        "첨단재생의료 안전 및 지원에 관한 규칙(후보)",
        "https://www.law.go.kr/법령/첨단재생의료안전및지원에관한규칙",
    ),
    (
        "LAW-ATMP-REV",
        "첨단바이오의약품의 품목허가·심사 규정(후보)",
        "https://www.law.go.kr/행정규칙/첨단바이오의약품의 품목허가·심사 규정",
    ),
    (
        "LAW-CDMO-DEC",
        "CDMO 특별법 시행령(후보)",
        "https://www.law.go.kr/법령/바이오의약품위탁개발생산기업등의규제지원에관한특별법시행령",
    ),
    (
        "LAW-CDMO-RULE",
        "CDMO 특별법 시행규칙(후보)",
        "https://www.law.go.kr/법령/바이오의약품위탁개발생산기업등의규제지원에관한특별법시행규칙",
    ),
    ("LAW-BE", "의약품동등성시험기준(후보)", "https://www.law.go.kr/행정규칙/의약품동등성시험기준"),
    ("LAW-OPENAPI", "법령 Open API 안내", "https://open.law.go.kr/"),
    ("MFDS-HOME", "식약처 첫 화면", "https://www.mfds.go.kr/"),
    (
        "MFDS-GMPHUB",
        "식약처 검색: 완제의약품 GMP 가이던스(기존)",
        MFDS_SEARCH + "완제의약품 제조 및 품질관리기준(GMP) 가이던스",
    ),
    ("MFDS-PUPSIT", "식약처 검색: PUPSIT(후보)", MFDS_SEARCH + "PUPSIT"),
    ("MFDS-LYO", "식약처 검색: 동결건조공정(후보)", MFDS_SEARCH + "동결건조공정"),
    ("MFDS-DI", "식약처 검색: 데이터 완전성(후보)", MFDS_SEARCH + "데이터 완전성"),
    (
        "MFDS-DI-ORIG",
        "식약처 공지: 데이터 완전성 평가지침 제정(행정지시)",
        "https://www.mfds.go.kr/brd/m_74/view.do?seq=43915",
    ),
    (
        "MFDS-DI-EXT",
        "식약처 공지: 데이터 완전성 평가지침 적용 확대(행정지시)",
        "https://www.mfds.go.kr/brd/m_74/view.do?seq=44308",
    ),
    (
        "MFDS-DI-BIO",
        "식약처 공지 검색: 바이오의약품 제조업체 데이터 완전성(후보)",
        MFDS_NOTICE + "바이오의약품 데이터 완전성",
    ),
    (
        "MFDS-DI-NEW",
        "식약처 공지 검색: 데이터 완전성(2022년 뒤 개정 공지 확인)",
        MFDS_NOTICE + "데이터 완전성",
    ),
    ("NIFDS", "식품의약품안전평가원", "https://www.nifds.go.kr/"),
    ("NEDRUG", "의약품안전나라", "https://nedrug.mfds.go.kr/"),
    ("KDCA", "질병관리청", "https://www.kdca.go.kr/"),
    ("DATAGO", "공공데이터포털", "https://www.data.go.kr/"),
]

DOC_LINK = re.compile(r"\.(pdf|hwpx?|docx?|xlsx?|zip)\b|/view\.do|fileDown|download", re.I)


def encode(url: str) -> str:
    """Percent-encode non-ASCII path/query (Korean) so urllib can send it."""
    p = urlsplit(url)
    path = quote(p.path, safe="/%()")
    query = quote(p.query, safe="=&%+()")
    return urlunsplit((p.scheme, p.netloc, path, query, ""))


def fetch(url: str, max_bytes: int) -> tuple[int | None, bytes, str, str]:
    """-> (status or None on network failure, body, content-type, error text)."""
    if not url.startswith("https://"):
        raise ValueError("https only: " + url)
    req = urllib.request.Request(encode(url), headers={"User-Agent": UA})  # noqa: S310 (https checked)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310
            return r.status, r.read(max_bytes), r.headers.get("Content-Type", ""), ""
    except urllib.error.HTTPError as e:
        return e.code, b"", e.headers.get("Content-Type", "") if e.headers else "", ""
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        reason = getattr(e, "reason", e)
        return None, b"", "", f"{type(e).__name__}: {reason}"[:120]


def parse_robots(text: str) -> list[tuple[bool, str]]:
    groups: list[tuple[list[str], list[tuple[bool, str]]]] = []
    agents: list[str] = []
    rules: list[tuple[bool, str]] = []
    in_rules = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, value = (x.strip() for x in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if in_rules:
                groups.append((agents, rules))
                agents, rules, in_rules = [], [], False
            agents.append(value.lower())
        elif key in ("allow", "disallow"):
            in_rules = True
            rules.append((key == "allow", value))
    if agents:
        groups.append((agents, rules))
    for wanted in (PRODUCT, "*"):
        chosen = [r for a, r in groups if wanted in a]
        if chosen:
            return [x for r in chosen for x in r]
    return []


def allowed(rules: list[tuple[bool, str]], url: str) -> bool:
    p = urlsplit(url)
    path = unquote(p.path or "/") + ("?" + p.query if p.query else "")
    best: tuple[int, bool] | None = None
    for allow, pattern in rules:
        if not pattern:
            continue
        rx = re.escape(pattern).replace(r"\*", ".*")
        if rx.endswith(r"\$"):
            rx = rx[:-2] + "$"
        if re.match(rx, path):
            key = (len(pattern), allow)
            if best is None or key > best:
                best = key
    return True if best is None else best[1]


def summarize(body: bytes) -> tuple[str, int, int]:
    text = body.decode("utf-8", errors="replace")
    m = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
    title = html.unescape(re.sub(r"\s+", " ", m.group(1))).strip()[:50] if m else ""
    hrefs = re.findall(r"href=[\"']([^\"']+)", text, re.I)
    docs = sum(1 for h in hrefs if DOC_LINK.search(h))
    return title, len(hrefs), docs


def refresh_target(body: bytes) -> str:
    """Small pages often only redirect by <meta refresh> or script: show where to."""
    text = body.decode("utf-8", errors="replace")
    m = re.search(r"http-equiv=[\"']?refresh[^>]*url=([^\"'>]+)", text, re.I) or re.search(
        r"location(?:\.href)?\s*=\s*[\"']([^\"']+)", text, re.I
    )
    return m.group(1).strip()[:80] if m else ""


FILE_TEXT = re.compile(r"[^/\\<>]{2,}\.(pdf|hwpx?|docx?|xlsx?|zip)\b", re.I)


def attachments(body: bytes) -> str:
    """File names shown as link text (board attachments), e.g. '...평가지침.pdf'."""
    text = body.decode("utf-8", errors="replace")
    names: list[str] = []
    for inner in re.findall(r"<a\b[^>]*>(.*?)</a>", text, re.I | re.S):
        t = html.unescape(re.sub(r"<[^>]+>|\s+", " ", inner)).strip()
        m = FILE_TEXT.search(t)
        if m and m.group(0).strip() not in names:
            names.append(m.group(0).strip()[:80])
    if not names:  # some boards show the file name outside <a> (button / onclick)
        visible = re.sub(r"<script.*?</script>|<style.*?</style>", " ", text, flags=re.I | re.S)
        visible = html.unescape(re.sub(r"<[^>]+>", "\n", visible))
        for line in visible.splitlines():
            m = FILE_TEXT.search(line.strip())
            if m and m.group(0).strip() not in names:
                names.append(m.group(0).strip()[:80])
    return " / ".join(names[:6])


def search_hits(url: str, body: bytes) -> tuple[str, str]:
    """For a board search URL (srchWord=): result count text and titles containing the word."""
    word = parse_qs(urlsplit(url).query).get("srchWord", [""])[0].strip()
    if not word:
        return "", ""
    text = body.decode("utf-8", errors="replace")
    total = re.search(r"총\s*(?:<[^>]+>\s*)*([\d,]+)\s*(?:<[^>]+>\s*)*건", text)
    titles = []
    for inner in re.findall(r"<a\b[^>]*>(.*?)</a>", text, re.I | re.S):
        t = html.unescape(re.sub(r"<[^>]+>|\s+", " ", inner)).strip()
        if word.split()[0] in t and t not in titles:
            titles.append(t[:70])
    return (total.group(1) if total else "?"), " / ".join(titles[:5])


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Korean on the Windows console
    last: dict[str, float] = {}
    robots: dict[str, str | list[tuple[bool, str]]] = {}
    results = []

    def wait(host: str) -> None:
        if host in last:
            time.sleep(max(0.0, last[host] + GAP_S - time.monotonic()))
        last[host] = time.monotonic()

    for tid, what, url in TARGETS:
        host = urlsplit(url).netloc
        row = {
            "id": tid,
            "what": what,
            "url": url,
            "robots": "",
            "status": "",
            "bytes": "",
            "title": "",
            "links": "",
            "doc_links": "",
            "total": "",
            "hits": "",
            "refresh": "",
            "files": "",
            "error": "",
        }
        if host not in robots:
            wait(host)
            st, body, _, err = fetch(f"https://{host}/robots.txt", 512 * 1024)
            if st is None or st >= 500:
                robots[host] = f"unreachable({st or err})"
            elif 400 <= st < 500:
                robots[host] = []
            else:
                robots[host] = parse_robots(body.decode("utf-8", errors="replace"))
        rules = robots[host]
        if isinstance(rules, str):
            row["robots"] = "robots_" + rules
            row["error"] = rules
        elif not allowed(rules, url):
            row["robots"] = "disallow"
            row["error"] = "robots rules: " + "; ".join(
                ("Allow: " if a else "Disallow: ") + pat for a, pat in rules[:6]
            )
        else:
            row["robots"] = "allow"
            wait(host)
            st, body, _, err = fetch(url, MAX_BYTES)
            row["status"] = str(st) if st is not None else "fail"
            row["error"] = err
            row["bytes"] = str(len(body))
            if body:
                row["title"], links, docs = summarize(body)
                row["links"], row["doc_links"] = str(links), str(docs)
                row["total"], row["hits"] = search_hits(url, body)
                row["files"] = attachments(body)
                if len(body) < 2000:
                    row["refresh"] = refresh_target(body)
        results.append(row)
        print(
            f"{tid:12} {row['robots']:22} {row['status']:5} {row['bytes']:>8}B "
            f"docs={row['doc_links'] or '-':>3}  {row['title'] or row['error']}"
        )
        if row["total"]:
            print(f"{'':12} -> 검색 결과 총 {row['total']}건 | {row['hits'] or '(제목 일치 없음)'}")
        if row["files"]:
            print(f"{'':12} -> 첨부: {row['files']}")
        if row["refresh"]:
            print(f"{'':12} -> 이동: {row['refresh']}")
        if row["robots"] == "disallow":
            print(f"{'':12} -> {row['error']}")

    out = Path(__file__).with_name("kr_check_result.csv")
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)
    ok = sum(1 for r in results if r["status"] == "200")
    print(f"\n200 OK {ok}/{len(results)}  ->  {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

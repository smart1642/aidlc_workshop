"""Probe candidate regulatory sources (research only, PEOPLE ONLY, by hand).

    RQA_LIVE=1 PYTHONPATH=. uv run python tests/live/probe_candidates.py [--only ID,ID] [--out PATH]
    RQA_LIVE=1 PYTHONPATH=. uv run python tests/live/probe_candidates.py --prefix KR-  # KR only

Reads tests/live/candidates.csv, and for each row:
  1. fetches robots.txt of the host once and checks the URL against it (Disallow -> skipped),
  2. GETs the URL (one request per row, min interval per host, honouring Crawl-delay),
  3. records status, final URL, content type, size, and a content check:
     HTML -> <title>, visible text length, number of PDF / document links,
     PDF  -> pages and extracted text length of the first pages,
     JSON -> top-level keys / item count, XML -> root tag and section count.
Writes a CSV (default: stdout). Nothing goes to AWS, nothing is written under config/.
Not in testpaths: CI and `make test` never run this file.
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import io
import json
import os
import re
import sys
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

import requests

from ingest.collect import robots

HERE = Path(__file__).resolve().parent
CANDIDATES = HERE / "candidates.csv"
UA = "rqa-collector/0.0-research (+personal research probe)"  # product token = robots group
MIN_INTERVAL_S = 3.0
HOST_INTERVAL_S = {"www.fda.gov": 60.0}  # same as config/sources.yaml (abuse detection)
MAX_BYTES = 30 * 1024 * 1024
TIMEOUT = (10, 40)
DOC_LINK = re.compile(
    r"\.(pdf|docx?|xlsx?|hwpx?|zip)(\?|$)|/download|/docview/|/media/\d+|/view\.do|fileDown", re.I
)


class _Html(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.links: list[str] = []
        self.text: list[str] = []
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style", "noscript"):
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag == "a":
            href = dict(attrs).get("href") or ""
            self.links.append(href)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript") and self._skip:
            self._skip -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data.strip()
        elif not self._skip and data.strip():
            self.text.append(data.strip())


def check_html(body: bytes) -> str:
    p = _Html()
    p.feed(body.decode("utf-8", errors="replace"))
    docs = [h for h in p.links if DOC_LINK.search(h)]
    text_len = sum(len(t) for t in p.text)
    return f"title={p.title[:80]!r} text={text_len} links={len(p.links)} doc_links={len(docs)}"


def check_pdf(body: bytes) -> str:
    import pdfplumber  # collect extra (make sync)

    with pdfplumber.open(io.BytesIO(body)) as pdf:
        pages = len(pdf.pages)
        sample = "".join((pg.extract_text() or "") for pg in pdf.pages[:3])
    head = re.sub(r"\s+", " ", sample)[:60]
    return f"pdf pages={pages} text_first3={len(sample)} head={head!r}"


def check_json(body: bytes) -> str:
    data = json.loads(body)
    if isinstance(data, dict):
        keys = list(data)[:6]
        n = next((len(v) for v in data.values() if isinstance(v, list)), None)
        return f"json keys={keys} first_list_len={n}"
    return f"json list_len={len(data)}"


def check_xml(body: bytes) -> str:
    import defusedxml.ElementTree as ET  # collect extra

    root = ET.fromstring(body)
    secs = sum(1 for e in root.iter() if e.tag.upper().startswith("DIV8"))
    return f"xml root={root.tag} sections={secs}"


def content_check(ctype: str, body: bytes) -> str:
    c = ctype.lower()
    try:
        if "pdf" in c or body[:5] == b"%PDF-":
            return check_pdf(body)
        if "json" in c:
            return check_json(body)
        if "xml" in c and "html" not in c:
            return check_xml(body)
        if "html" in c:
            return check_html(body)
    except Exception as e:  # report and go on: one bad page must not stop the probe
        return f"check_error={type(e).__name__}: {e}"[:200]
    return f"other ctype, {len(body)} bytes"


class Probe:
    def __init__(self) -> None:
        self.s = requests.Session()
        self.s.headers["User-Agent"] = UA
        self.robots: dict[str, robots.RobotsRules] = {}
        self.last: dict[str, float] = {}

    def _wait(self, host: str, delay: float) -> None:
        gap = max(MIN_INTERVAL_S, HOST_INTERVAL_S.get(host, 0.0), delay)
        prev = self.last.get(host)
        if prev is not None:
            time.sleep(max(0.0, prev + gap - time.monotonic()))
        self.last[host] = time.monotonic()

    def _robots(self, scheme: str, host: str) -> robots.RobotsRules:
        """Same rules as the collector (ingest/collect/robots.py, RFC 9309 exact token)."""
        if host in self.robots:
            return self.robots[host]
        self._wait(host, 0)
        try:
            r = self.s.get(f"{scheme}://{host}/robots.txt", timeout=TIMEOUT, allow_redirects=True)
            res = robots.from_response(r.status_code, r.content, max_bytes=512 * 1024)
        except requests.RequestException:
            res = robots.from_response(None, b"", max_bytes=0)
        self.robots[host] = res
        return res

    def run(self, row: dict[str, str]) -> dict[str, str]:
        url = row["url"]
        parts = urlsplit(url)
        host = parts.netloc
        out = {k: row[k] for k in ("cand_id", "group", "agency", "region", "kind", "url")}
        out.update(robots="", status="", final_url="", ctype="", bytes="", seconds="", check="")
        rp = self._robots(parts.scheme, host)
        if rp.unreachable:
            out["robots"] = "robots_unreachable"
            return out
        if not rp.allowed(url):
            out["robots"] = "disallow"
            return out
        delay = float(rp.crawl_delay or 0)
        out["robots"] = f"allow{' delay=' + str(int(delay)) if delay else ''}"
        self._wait(host, delay)
        t0 = time.monotonic()
        try:
            r = self.s.get(url, timeout=TIMEOUT, stream=True)
            body = r.raw.read(MAX_BYTES + 1, decode_content=True)
        except requests.RequestException as e:
            out["status"] = f"error:{type(e).__name__}"
            out["check"] = str(e)[:160]
            return out
        out["seconds"] = f"{time.monotonic() - t0:.1f}"
        out["status"] = str(r.status_code)
        out["final_url"] = r.url if r.url != url else ""
        out["ctype"] = r.headers.get("Content-Type", "")[:40]
        out["bytes"] = str(len(body))
        if r.ok:
            out["check"] = content_check(out["ctype"], body)
        return out


def main(argv: list[str] | None = None) -> int:
    if os.environ.get("RQA_LIVE") != "1":
        print("set RQA_LIVE=1 to run by hand (calls real sites)", file=sys.stderr)
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--prefix", default="", help="only cand_id starting with this, e.g. KR-")
    ap.add_argument("--out", default="")
    a = ap.parse_args(argv)
    only = {x for x in a.only.split(",") if x}
    with CANDIDATES.open(encoding="utf-8") as f:
        rows = [
            r
            for r in csv.DictReader(f)
            if (not only or r["cand_id"] in only) and r["cand_id"].startswith(a.prefix)
        ]
    probe = Probe()
    fields = [
        "cand_id",
        "group",
        "agency",
        "region",
        "kind",
        "url",
        "robots",
        "status",
        "final_url",
        "ctype",
        "bytes",
        "seconds",
        "check",
    ]
    with contextlib.ExitStack() as stack:
        sink = (
            stack.enter_context(open(a.out, "w", encoding="utf-8", newline=""))
            if a.out
            else sys.stdout
        )
        w = csv.DictWriter(sink, fieldnames=fields)
        w.writeheader()
        for row in rows:
            res = probe.run(row)
            w.writerow(res)
            sink.flush()
            print(res["cand_id"], res["robots"], res["status"], res["check"][:100], file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

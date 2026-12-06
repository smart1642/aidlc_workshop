"""Real-site collect checks, one request at a time. PEOPLE ONLY, by hand (15-test-strategy.md).

    RQA_LIVE=1 RQA_COLLECTOR_CONTACT=<your contact> \
        uv run pytest -m live tests/live/test_collect_live.py -s -k robots
    RQA_LIVE=1 RQA_LIVE_SITE=PUB-FDA-001 ... -k one_row     # one http row, nothing written
    RQA_LIVE=1 RQA_LAW_API_KEY=<key> ... -k law_api        # needs api.base_url (H-61 · H-29)

Not in testpaths and marked `live`: CI and `make test` never run these. Nothing is written to
AWS; the outcome is printed so a person can fix sources.yaml (link_pattern, formats, H-27) or
the API field names (TODO(H-29)) and cut a short fake fixture for tests/unit from it.
Requests follow robots.txt and the source's min_interval_s like the Lambda does.
"""

from __future__ import annotations

import os
import time
from urllib.parse import urljoin

import pytest

from ingest.collect import VERSION, core, robots
from ingest.collect.config import load_sources, render_user_agent
from ingest.collect.http import Fetcher, Urllib3Transport
from ingest.collect.lawapi import LawApi
from ingest.collect.targets import item_for, read_rows
from rqa_common.config import bundle_path, thresholds

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(os.environ.get("RQA_LIVE") != "1", reason="set RQA_LIVE=1 to run by hand"),
]


def _fetcher() -> Fetcher:
    cfg = load_sources()
    template = str(cfg.defaults.get("user_agent"))
    ua, missing = render_user_agent(template, VERSION, os.environ.get("RQA_COLLECTOR_CONTACT"))
    if missing:
        pytest.skip("set RQA_COLLECTOR_CONTACT: sites should see who is asking (D-028)")
    t = thresholds()
    return Fetcher(Urllib3Transport(), ua, read_timeout=float(t.get_int("collect.read_timeout_s")))


def test_robots_of_every_source() -> None:
    cfg = load_sources()
    f = _fetcher()
    max_bytes = thresholds().get_int("collect.robots_max_bytes")
    for code, src in cfg.sources.items():
        for host in src["allowed_domains"]:
            resp = f.get("https://" + host + "/robots.txt", [host], max_bytes=max_bytes)
            rules = robots.from_response(resp.status, resp.body, max_bytes=max_bytes)
            print(
                code,
                host,
                resp.status,
                "crawl_delay=",
                rules.crawl_delay,
                "unreachable=",
                rules.unreachable,
            )
            time.sleep(1.0)


def test_one_row() -> None:
    site = os.environ.get("RQA_LIVE_SITE")
    if not site:
        pytest.skip("set RQA_LIVE_SITE=<site_code of an http row>")
    cfg = load_sources()
    rows = {
        r["site_code"]: r for r in read_rows(bundle_path("config/targets_public.csv").read_bytes())
    }
    item = item_for(cfg, rows[site])
    if item["skip"] or item["api_kind"]:
        pytest.skip(site + " is not an http row: " + str(item["skip"] or item["api_kind"]))
    src = cfg.source_cfg(item["source"])
    host = core.host_of(item["url"])
    f = _fetcher()
    r = f.get("https://" + host + "/robots.txt", [host])
    rules = robots.from_response(r.status, r.body, max_bytes=512000)
    assert rules.allowed(item["url"]), "robots.txt disallows this URL: do not fetch it"
    time.sleep(
        core.wait_seconds(
            float(src["rate_limit"]["min_interval_s"]), rules.crawl_delay, cap=60, skip=False
        )
    )
    resp = f.get(item["url"], list(src["allowed_domains"]))
    print(
        site,
        resp.status,
        resp.url,
        resp.header("content-type"),
        len(resp.body),
        "format=",
        core.sniff_format(resp.body),
    )
    if core.sniff_format(resp.body) == "html":
        html = core.decode_html(resp.body, resp.header("content-type"))
        links = [urljoin(resp.url, href) for href, _ in core.html_links(html)]
        for link in [u for u in links if u.lower().endswith((".pdf", ".hwpx", ".hwp"))][:20]:
            print("  link:", link)


def test_law_api() -> None:
    cfg = load_sources()
    api = cfg.source_cfg("LAW").get("api") or {}
    key = os.environ.get("RQA_LAW_API_KEY")
    if not api.get("base_url") or not key:
        pytest.skip("needs api.base_url in sources.yaml (H-61) and RQA_LAW_API_KEY")
    law = LawApi(api["base_url"], key, Urllib3Transport(), _fetcher().user_agent)
    for hit in law.search("law", "약사법")[:5]:
        print(hit)

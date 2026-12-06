"""A small fake sources.yaml for collect tests (hosts under .example.test, no real site)."""

from __future__ import annotations

import copy
from typing import Any

from ingest.collect.config import SourcesConfig, validate

HOST = "docs.example.test"
FILES = "files.example.test"
API_HOST = "law.example.test"

BASE: dict[str, Any] = {
    "schema_version": "1.0",
    "defaults": {
        "user_agent": "rqa-collector/{version} (+{contact})",
        "rate_limit": {"min_interval_s": 0.4, "max_concurrency": 1, "connect_timeout_s": 10},
        "robots": {"respect": True},
        "hash": {"mode": "text", "strip_patterns": []},
        "formats": ["api", "hwpx", "pdf", "hwp", "html"],
        "size": {
            "pdf": [200, 1000000],
            "hwpx": [100, 1000000],
            "html": [100, 1000000],
            "api": [20, 1000000],
            "xml": [20, 1000000],
        },
        "scan": {"min_chars_per_page": 50},
        "unzip": {"max_bytes": 10000000},
        "block_patterns": [],
    },
    "sources": [
        {
            "source": "FDA",
            "name": "Fake agency",
            "stratum": "FDA",
            "site_code_pattern": "^PUB-FDA-",
            "allowed_domains": [HOST, FILES],
            "trust": "web_official",
            "license": "fake",
            "attribution": "fake",
            "rate_limit": {"min_interval_s": 1.5},
            "formats": ["pdf"],
            "block_patterns": ["/sorry", "Access Denied"],
            "date_rules": {"approved": False, "fields": []},
        },
        {
            "source": "LAW",
            "name": "Fake law centre",
            "stratum": "LAW",
            "site_code_pattern": "^PUB-LAW-",
            "allowed_domains": [API_HOST],
            "trust": "api_official",
            "license": "fake",
            "attribution": "fake",
            "api": {"secret": "rqa/law-api"},
            "formats": ["api"],
        },
    ],
    "docs": [
        {
            "doc_id": "FDA-LINKED",
            "source": "FDA",
            "site_code": "PUB-FDA-002",
            "title": "Linked",
            "match": {"link_pattern": "/files/.*\\.pdf$"},
        },
        {
            "doc_id": "FDA-DIRECT",
            "source": "FDA",
            "site_code": "PUB-FDA-003",
            "title": "Direct",
            "url": "https://" + FILES + "/direct.pdf",
        },
        {
            "doc_id": "FDA-BROWSER",
            "source": "FDA",
            "site_code": "PUB-FDA-004",
            "fetch": {"browser": True},
        },
        {"doc_id": "LAW-A", "source": "LAW", "site_code": "PUB-LAW-001", "title": "가짜법"},
        {
            "doc_id": "LAW-A-OLD",
            "source": "LAW",
            "site_code": "PUB-LAW-002",
            "title": "가짜법",
            "kind": "version_of",
            "version_of": "LAW-A",
        },
    ],
}

COLUMNS = (
    "site_code",
    "url",
    "source",
    "stratum",
    "category",
    "title",
    "kind",
    "doc_type",
    "fetch",
    "dup_of",
    "note",
)


def cfg(**source_changes: Any) -> SourcesConfig:
    data = copy.deepcopy(BASE)
    for key, value in source_changes.items():
        data["sources"][0][key] = value
    return validate(data)


def with_api(base_url: str) -> SourcesConfig:
    data = copy.deepcopy(BASE)
    data["sources"][1]["api"]["base_url"] = base_url
    return validate(data)


def row(
    site: str,
    url: str,
    *,
    fetch: str = "http",
    kind: str = "regulation",
    dup_of: str = "",
    title: str = "t",
) -> dict[str, str]:
    source = site.split("-")[1]
    return {
        "site_code": site,
        "url": url,
        "source": source,
        "stratum": source,
        "category": "해외",
        "title": title,
        "kind": kind,
        "doc_type": "guideline",
        "fetch": fetch,
        "dup_of": dup_of,
        "note": "",
    }


ROWS = [
    row("PUB-FDA-001", "https://" + HOST + "/plain.pdf"),
    row("PUB-FDA-002", "https://" + HOST + "/page"),
    row("PUB-FDA-003", "https://" + HOST + "/hub", fetch="hub_match"),
    row("PUB-FDA-004", "https://" + HOST + "/js"),
    row("PUB-FDA-005", "https://" + HOST + "/list", kind="list_page"),
    row("PUB-FDA-006", "https://" + HOST + "/hub2", fetch="hub_search"),
    row("PUB-FDA-007", "https://" + HOST + "/plain.pdf", dup_of="PUB-FDA-001"),
    row("PUB-LAW-001", "https://" + API_HOST + "/법령/가짜법", fetch="api_law", title="가짜법"),
    row(
        "PUB-LAW-002",
        "https://" + API_HOST + "/법령/가짜법/(7,20240101)",
        fetch="api_law",
        kind="version_of",
        title="가짜법",
    ),
]

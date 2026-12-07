"""Input rows + document rows -> document items (06-collect-dates.md 4.4 · 6.1, D-029 · D-034).

Pure: used by the `rqa-collect-targets` Lambda and by `cli.py plan`. Rows join document rows on
site_code only (never on the URL). `kind` comes from the document row, then the input row, then
the source's kind_default, and is never re-classified from responses (D-034).
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from rqa_common.enums import FetchRoute, Kind
from rqa_common.errors import ConfigError

from .config import DOMESTIC_SOURCES, SourcesConfig
from .core import R

INPUT_COLUMNS = (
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
AUTO_ROUTES = frozenset(
    {FetchRoute.API_LAW.value, FetchRoute.API_ADMRUL.value, FetchRoute.HTTP.value}
)
HUB_ROUTES = frozenset({FetchRoute.HUB_MATCH.value, FetchRoute.HUB_SEARCH.value})
API_KIND = {FetchRoute.API_LAW.value: "law", FetchRoute.API_ADMRUL.value: "admrul"}


def read_rows(data: bytes) -> list[dict[str, str]]:
    """Input CSV (UTF-8, BOM allowed) with the 11 input columns."""
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    missing = [c for c in INPUT_COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise ConfigError("input CSV misses columns: " + ", ".join(missing))
    return [{c: (r.get(c) or "").strip() for c in INPUT_COLUMNS} for r in reader]


def rows_csv(rows: Iterable[Mapping[str, str]]) -> bytes:
    """manifests/input/{run_id}.csv: the 11 input columns, UTF-8 with BOM, LF."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(INPUT_COLUMNS)
    for row in rows:
        writer.writerow([row.get(c, "") for c in INPUT_COLUMNS])
    return ("﻿" + buf.getvalue()).encode("utf-8")


def union_rows(
    targets: Sequence[Mapping[str, str]], *inputs: Sequence[Mapping[str, str]]
) -> list[dict[str, str]]:
    """Union of the inputs' site_codes, in targets order, 11 columns only (4.4, D-031)."""
    wanted = {r["site_code"] for rows in inputs for r in rows}
    known = {r["site_code"] for r in targets}
    unknown = sorted(wanted - known)
    if unknown:
        raise ConfigError("site_code not in the input list: " + ", ".join(unknown))
    return [{c: r.get(c, "") for c in INPUT_COLUMNS} for r in targets if r["site_code"] in wanted]


@dataclass
class Targets:
    items: list[dict[str, Any]] = field(default_factory=list)
    dups: list[dict[str, str]] = field(default_factory=list)
    rows: list[dict[str, str]] = field(default_factory=list)

    @property
    def expected_count(self) -> int:
        return len(self.rows)

    def sources(self) -> list[dict[str, Any]]:
        """[{source, n}] in first-seen order (one Discover branch per source)."""
        counts: dict[str, int] = {}
        for item in self.items:
            counts[item["source"]] = counts.get(item["source"], 0) + 1
        return [{"source": s, "n": n} for s, n in counts.items()]

    def auto(self) -> list[dict[str, Any]]:
        return [i for i in self.items if not i.get("skip")]

    def manual(self) -> list[dict[str, Any]]:
        return [i for i in self.items if i.get("skip")]


def build_targets(
    cfg: SourcesConfig, rows: Sequence[Mapping[str, str]], *, browser: bool = False
) -> Targets:
    """Document items of 6.1. Errors (unknown source, version_of without a row) raise.

    `browser`: the browser Lambda is deployed (feature playwright, Q03 14.3). Off, browser rows
    stay `skip: manual_required` as in the 1st phase."""
    cfg.check_input(rows)
    out = Targets(rows=[dict(r) for r in rows])
    for row in rows:
        if row.get("dup_of"):
            out.dups.append({"site_code": row["site_code"], "dup_of": row["dup_of"]})
            continue
        out.items.append(item_for(cfg, row, browser=browser))
    return out


def item_for(
    cfg: SourcesConfig, row: Mapping[str, str], *, browser: bool = False
) -> dict[str, Any]:
    source = row["source"]
    src = cfg.source(source)
    doc = cfg.docs_by_site.get(row["site_code"])
    kind = (
        (doc or {}).get("kind")
        or row.get("kind")
        or src.get("kind_default")
        or (Kind.REGULATION.value)
    )
    if kind == Kind.VERSION_OF.value:
        if doc is None or not doc.get("version_of"):
            raise ConfigError(row["site_code"] + ": kind version_of needs a document row")
        parent = cfg.doc(doc["version_of"])
        doc_id = parent["doc_id"] if parent else doc["version_of"]
    else:
        doc_id = doc["doc_id"] if doc else row["site_code"]
    merged = cfg.doc_cfg(source, doc)
    route = row.get("fetch", "")
    direct = (doc or {}).get("url")
    fetch = dict((doc or {}).get("fetch") or {})
    browser_doc = bool(fetch.get("browser"))
    # Q03 (14.3): a document row fetch.browser, or an input row `browser` without a direct URL
    wants_browser = browser_doc or (route == FetchRoute.BROWSER.value and not direct)
    skip = api_kind = None
    if wants_browser and not browser:  # feature playwright off: the 1st-phase manual route
        skip, effective = R.MANUAL_REQUIRED, FetchRoute.BROWSER.value
    elif wants_browser:
        effective = FetchRoute.BROWSER.value
    elif direct:
        effective = FetchRoute.HTTP.value  # D-029: a direct URL beats the manual route
    elif route in API_KIND:
        effective, api_kind = route, API_KIND[route]
    elif route == FetchRoute.HTTP.value:
        effective = route
    elif route in HUB_ROUTES and merged.get("hub") is not None:
        effective = route  # Q02 (14.2): the source has hub matching rules -> automatic
    else:
        skip, effective = R.MANUAL_REQUIRED, route
    return {
        "doc_id": doc_id,
        "source": source,
        "site_code": row["site_code"],
        "url": direct or row["url"],
        "input_url": row["url"],
        "direct_url": bool(direct),
        "kind": kind,
        "title": (doc or {}).get("title") or row.get("title") or "",
        "doc_type": (doc or {}).get("doc_type") or row.get("doc_type") or None,
        "lang": (doc or {}).get("lang") or ("ko" if source in DOMESTIC_SOURCES else "en"),
        "issuer": (doc or {}).get("issuer") or source,
        "doc_status": (doc or {}).get("doc_status") or "final",
        "fetch_route": effective,
        "input_fetch_route": route,
        "formats": list(merged.get("formats") or []),
        "link_pattern": (merged.get("match") or {}).get("link_pattern"),
        "api_kind": api_kind,
        "api_params": (doc or {}).get("api_params"),
        "fetch_browser": browser_doc,
        "fetch_wait_for": fetch.get("wait_for"),
        "fetch_main_link": fetch.get("main_link"),
        "fetch_version": fetch.get("version"),
        # 14.2 · 14.3: an http HTML body with too little text is rendered again by the browser
        "browser_retry": browser and effective == FetchRoute.HTTP.value and not skip,
        "expected_clauses": (doc or {}).get("expected_clauses"),
        "skip": skip,
        "hub": dict(merged["hub"]) if effective in HUB_ROUTES and not skip and not direct else None,
        "attach_pattern": (merged.get("match") or {}).get("attach_pattern"),
        "robots_override": bool((doc or {}).get("robots_override")),
        "stratum": row.get("stratum") or src.get("stratum"),
        "category": row.get("category", ""),
        "trust": merged.get("trust"),
    }


def plan_counts(t: Targets) -> dict[str, Any]:
    """Numbers `cli.py plan` prints: rows, auto/manual targets, routes, kinds, per stratum."""
    by_route: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    by_stratum: dict[str, dict[str, int]] = {}
    for row in t.rows:
        by_route[row["fetch"]] = by_route.get(row["fetch"], 0) + 1
        by_kind[row["kind"]] = by_kind.get(row["kind"], 0) + 1
    for item in t.items:
        s = by_stratum.setdefault(item["stratum"], {"auto": 0, "manual": 0})
        s["manual" if item.get("skip") else "auto"] += 1
    return {
        "rows": t.expected_count,
        "auto": len(t.auto()),
        "manual": len(t.manual()),
        "dups": len(t.dups),
        "fetch_route": dict(sorted(by_route.items(), key=lambda kv: -kv[1])),
        "kind": dict(sorted(by_kind.items(), key=lambda kv: -kv[1])),
        "stratum": by_stratum,
    }

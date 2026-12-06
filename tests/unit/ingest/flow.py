"""Shared set-up for pipeline and handler tests: moto data stack + fake transport + Deps."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import pytest

from ingest.collect.handlers import discover, download, finalize, reason
from ingest.collect.handlers import targets as targets_handler
from ingest.collect.handlers.deps import Deps
from ingest.collect.store import Store
from ingest.collect.targets import rows_csv
from rqa_common.adapters.dynamodb import DynamoRegistry
from rqa_common.adapters.s3 import S3ObjectStore
from rqa_common.config import thresholds
from rqa_common.logging import get_logger
from tests.unit.ingest import fake_cfg as f
from tests.unit.ingest.docs import LONG_EN, make_pdf, page
from tests.unit.ingest.fakes import FakeTransport
from tests.unit.moto_aws import data_stack

DAY1 = datetime(2026, 12, 4, 1, tzinfo=UTC)
DAY2 = datetime(2026, 12, 5, 1, tzinfo=UTC)
PDF_A = make_pdf([[LONG_EN[:90], LONG_EN[90:180]], [LONG_EN[180:]]])
PDF_B = make_pdf([[LONG_EN[:90]], ["Revised text of the fake guideline, second edition."]])
ROBOTS = b"User-agent: *\nDisallow: /private/\nCrawl-delay: 2\n"


@dataclass
class Clock:
    moment: datetime = DAY1
    sleeps: list[float] = field(default_factory=list)

    def now(self) -> datetime:
        return self.moment


def site(t: FakeTransport) -> None:
    """The fake site: robots, a plain PDF, a page with a body link, a direct URL, a list page."""
    t.add("https://" + f.HOST + "/robots.txt", ROBOTS)
    t.add("https://" + f.FILES + "/robots.txt", status=404)
    t.add("https://" + f.HOST + "/plain.pdf", PDF_A, content_type="application/pdf", etag='"a1"')
    t.add(
        "https://" + f.HOST + "/page",
        page('<p>Guide</p><a href="/files/g.pdf">PDF</a>'),
        content_type="text/html; charset=utf-8",
    )
    t.add("https://" + f.HOST + "/files/g.pdf", PDF_A, content_type="application/pdf")
    t.add("https://" + f.FILES + "/direct.pdf", PDF_A, content_type="application/pdf")
    t.add(
        "https://" + f.HOST + "/list",
        page("<ul><li>2025 season</li><li>2026</li></ul>"),
        content_type="text/html",
    )


@contextmanager
def make_deps(monkeypatch: pytest.MonkeyPatch, repo_root: Any) -> Iterator[Deps]:
    """Used by the `deps` fixture in conftest.py."""
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(repo_root))
    with data_stack(monkeypatch):
        clock = Clock()
        t = FakeTransport()
        site(t)
        d = Deps(
            store=Store(DynamoRegistry(), S3ObjectStore()),
            cfg=f.cfg(),
            thresholds=thresholds(),
            transport=t,
            contact="ops@example.test",
            now=clock.now,
            sleep=clock.sleeps.append,
            secret=lambda name: "fake-key",
            account_id=lambda: "111111111111",
        )
        d.clock = clock  # type: ignore[attr-defined]
        yield d


def put_input(deps: Deps, run_id: str, rows: list[dict[str, str]] | None = None) -> str:
    key = "manifests/input/" + run_id + ".csv"
    deps.store.objects.put(
        key, rows_csv(rows if rows is not None else f.ROWS), content_type="text/csv"
    )
    return key


def run_all(
    deps: Deps,
    run_id: str,
    rows: list[dict[str, str]] | None = None,
    *,
    reason_llm: Any = None,
    trigger: str = "manual",
) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, Any]]:
    """targets -> discover per source -> download per item (-> reason step for NEW / CHANGED
    versions when `reason_llm` is given) -> finalize, like the state machine."""
    out = targets_handler.run(
        {"run_id": run_id, "trigger": trigger, "input_csv": put_input(deps, run_id, rows)}, deps
    )
    discovered = []
    results: dict[str, dict[str, Any]] = {}
    for src in out["sources"]:
        d = discover.run(src, deps)
        res = [download.run(item, deps) for item in d["items"]]
        if reason_llm is not None:
            rdeps = reason.ReasonDeps(
                store=deps.store,
                thresholds=deps.thresholds,
                llm=reason_llm,
                log=get_logger("test.reason"),
            )
            res = [reason.run(r, rdeps) if reason.eligible(r) else r for r in res]
        results.update({r["site_code"]: r for r in res})
        discovered.append({"source": d["source"], "status": "OK", "results": res})
    fin = finalize.run({"targets_key": out["targets_key"], "discovered": discovered}, deps)
    return out, results, fin

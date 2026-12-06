"""The real kordoc engine on the local Node (07-parse-ingest-kb.md 2, 03-architecture.md 8).

Runs only when KORDOC_CLI points to an installed engine (`make engine-smoke`, the CI step of the
same name: Node from .nvmrc, kordoc from ingest/parse/package-lock.json). Same synthetic PDF and
the same keys as the pdfplumber path; no network (the engine runs in a local worker process).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from ingest.parse.adapters import run_adapter
from ingest.parse.adapters.kordoc import engine_version, sdk_engine
from ingest.parse.headers import assign_labels, mark_headers
from ingest.parse.split import SplitContext, split
from tests.unit.parse import fixtures as fx

CLI = os.environ.get("KORDOC_CLI", "")
pytestmark = pytest.mark.skipif(not CLI or not Path(CLI).is_file(), reason="KORDOC_CLI not set")


def test_engine_version_matches_the_pin() -> None:
    import json

    pkg = Path(CLI).resolve().parents[1] / "package.json"
    assert json.loads(pkg.read_text(encoding="utf-8"))["version"] == engine_version()


def test_engine_parses_the_synthetic_pdf(rules: Any) -> None:
    out = run_adapter(fx.english_pdf(), kordoc_engine=sdk_engine, scan_min_chars=20)
    assert out.adapter == "kordoc"
    assert out.pages == 3
    mark_headers(out.blocks, min_pages=3)
    assign_labels(out.blocks, rules.method("numbered"))
    res = split(out.blocks, "numbered", SplitContext("EMA", "EMA-GMP-CH5", out.title), rules)
    assert [d.key for d in res.drafts] == fx.ENGLISH_KEYS

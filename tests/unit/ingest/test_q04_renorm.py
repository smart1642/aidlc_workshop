"""Q04 re-normalization (06-collect-dates.md 7.1 · 14.1, D-103): when hash_norm_version changed,
past raw/ bodies are hashed again with today's rules before a row is called CHANGED."""

from __future__ import annotations

from typing import Any

import pytest

pytest.importorskip("moto")

from ingest.collect import core, renorm
from ingest.collect.core import Judgement, Prior
from ingest.collect.handlers.deps import Deps
from tests.unit.ingest import fake_cfg as f
from tests.unit.ingest.docs import LONG_EN, make_pdf
from tests.unit.ingest.flow import DAY2, run_all

PLAIN = "https://" + f.HOST + "/plain.pdf"
ROW = [f.ROWS[0]]
STRIP = {"mode": "text", "strip_patterns": [r"^Last updated.*$"]}


def _body(day: str) -> bytes:
    return make_pdf([[LONG_EN[:90], LONG_EN[90:180]], [LONG_EN[180:], "Last updated " + day]])


def _rules_changed(deps: Deps, monkeypatch: pytest.MonkeyPatch, *, bump: bool) -> dict[str, Any]:
    """Run 1 under n1 without strip rules; run 2 with a strip rule (and n2 when `bump`)."""
    deps.transport.add(PLAIN, _body("2026-12-01"), content_type="application/pdf")  # type: ignore[attr-defined]
    run_all(deps, "collect-2026-12-04", ROW)
    deps.cfg = f.cfg(hash=STRIP)
    if bump:
        monkeypatch.setattr(core, "HASH_NORM_VERSION", "n2")
        monkeypatch.setattr(renorm, "HASH_NORM_VERSION", "n2")
    deps.transport.add(PLAIN, _body("2026-12-05"), content_type="application/pdf")  # type: ignore[attr-defined]
    deps.clock.moment = DAY2  # type: ignore[attr-defined]
    return run_all(deps, "collect-2026-12-05", ROW)[1]["PUB-FDA-001"]


def test_bumped_norm_version_finds_the_same_text(
    deps: Deps, monkeypatch: pytest.MonkeyPatch
) -> None:
    row = _rules_changed(deps, monkeypatch, bump=True)
    assert row["status"] == "UNCHANGED"
    pk = "DOC#FDA#PUB-FDA-001"
    versions = deps.store.registry.query(pk, "VER#")
    assert len(versions) == 1  # no new version
    assert versions[0]["renorm_version"] == "n2"  # cached for the next run
    assert versions[0]["renorm_hash"] == row["content_hash"]
    res = deps.store.registry.get(pk, "RES#collect-2026-12-05#PUB-FDA-001")
    assert res is not None
    assert res["linked_sk"] == versions[0]["SK"]


def test_same_rules_without_bump_are_changed(deps: Deps, monkeypatch: pytest.MonkeyPatch) -> None:
    # the rule change without a version bump: the run says CHANGED (7.1, documented behaviour)
    row = _rules_changed(deps, monkeypatch, bump=False)
    assert row["status"] == "CHANGED"


def test_cached_hash_is_used_without_reading_raw(
    deps: Deps, monkeypatch: pytest.MonkeyPatch
) -> None:
    _rules_changed(deps, monkeypatch, bump=True)
    reads: list[str] = []
    real_get = deps.store.objects.get

    def spy(key: str) -> bytes:
        reads.append(key)
        return real_get(key)

    monkeypatch.setattr(deps.store.objects, "get", spy)
    deps.transport.add(PLAIN, _body("2026-12-06"), content_type="application/pdf")  # type: ignore[attr-defined]
    row = run_all(deps, "collect-2026-12-06", ROW)[1]["PUB-FDA-001"]
    assert row["status"] == "UNCHANGED"
    assert not [k for k in reads if k.startswith("raw/")]


def test_budget_zero_reads_nothing(deps: Deps, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(deps.thresholds, "get_int", lambda key: 0)
    prior = Prior(versions=[{"PK": "P", "SK": "VER#x", "hash_norm_version": "n0", "s3_key": "k"}])
    first = Judgement("CHANGED", "old")
    got = renorm.rejudge(
        deps.store, deps.thresholds, "regulation", "f", "h", prior, first, _rules()
    )
    assert got is first


def _rules() -> renorm.HashRules:
    return renorm.HashRules("text", [], 200, ["pdf"], 10_000_000, 50, 1024)


def test_unreadable_raw_and_unversioned_kinds_keep_the_judgement(deps: Deps) -> None:
    deps.store.objects.put("raw/FDA/X/bad.pdf", b"not a pdf at all", content_type="application/pdf")
    prior = Prior(
        versions=[
            {"PK": "P", "SK": "VER#x", "hash_norm_version": "n0", "s3_key": "raw/FDA/X/bad.pdf"}
        ]
    )
    first = Judgement("CHANGED", "old")
    assert (
        renorm.rejudge(deps.store, deps.thresholds, "regulation", "f", "h", prior, first, _rules())
        is first
    )
    assert (
        renorm.rejudge(deps.store, deps.thresholds, "list_page", "f", "h", prior, first, _rules())
        is first
    )
    unchanged = Judgement("UNCHANGED", "h")
    assert (
        renorm.rejudge(
            deps.store, deps.thresholds, "regulation", "f", "h", prior, unchanged, _rules()
        )
        is unchanged
    )


def test_stale_versions_order_latest_first() -> None:
    prior = Prior(
        latest={"ver_sk": "VER#b"},
        versions=[
            {"SK": "VER#a", "version_ord": 3, "hash_norm_version": "n0", "s3_key": "a"},
            {"SK": "VER#b", "version_ord": 1, "hash_norm_version": "n0", "s3_key": "b"},
            {
                "SK": "VER#c",
                "version_ord": 2,
                "hash_norm_version": core.HASH_NORM_VERSION,
                "s3_key": "c",
            },
            {"SK": "VER#d", "version_ord": 9, "hash_norm_version": "n0"},  # no body kept
        ],
    )
    assert [v["SK"] for v in renorm.stale_versions(prior)] == ["VER#b", "VER#a"]

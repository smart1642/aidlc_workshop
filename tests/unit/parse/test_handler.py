"""`rqa-parse-lambda` on moto S3 / DynamoDB (07-parse-ingest-kb.md 3, no real AWS)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest

pytest.importorskip("moto")

from ingest.collect.config import load_sources
from ingest.parse import handler as h
from ingest.parse import pipeline
from rqa_common import ids
from rqa_common.adapters.dynamodb import DynamoRegistry
from rqa_common.adapters.s3 import S3ObjectStore
from rqa_common.config import parse_thresholds
from rqa_common.dates import DateResult
from rqa_common.errors import ConfigError
from tests.unit.helpers import REPO_ROOT
from tests.unit.moto_aws import data_stack
from tests.unit.parse import fixtures as fx
from tests.unit.parse.test_split import _boom

RUN = "ingest-2026-12-10"
SRC, DOC = "LAW", "LAW-VIRTUAL-ACT"
PK = "DOC#" + SRC + "#" + DOC


@pytest.fixture
def deps(monkeypatch: pytest.MonkeyPatch) -> Iterator[h.Deps]:
    with data_stack(monkeypatch):
        yield h.Deps(
            store=S3ObjectStore(),
            registry=DynamoRegistry(),
            cfg=load_sources(REPO_ROOT / "config/sources.yaml"),
            thresholds=parse_thresholds((REPO_ROOT / "config/thresholds.yaml").read_text("utf-8")),
            rules=__import__("ingest.parse.rules", fromlist=["load_rules"]).load_rules(),
            kordoc_engine=_boom,
        )


def _put_raw(
    deps: h.Deps, data: bytes, ext: str, *, chash: str, vid: str = "2026-12-10"
) -> dict[str, Any]:
    sha = ids.file_sha(data)
    key = "raw/" + SRC + "/" + DOC + "/" + sha + "." + ext
    meta_key = "raw/" + SRC + "/" + DOC + "/" + sha + ".meta.json"
    deps.store.put(key, data)
    meta = {
        "fetched_at": "2026-12-10T01:02:03Z",
        "file_name": "law." + ext,
        "http": {"content_type": "application/xml"},
        "version_provisional": {
            "version_id": vid,
            "version_basis": "collection",
            "version_label": "제20001호",
        },
    }
    deps.store.put(meta_key, json.dumps(meta).encode())
    return {
        "source": SRC,
        "doc_id": DOC,
        "url": "https://example.org/law",
        "s3_key": key,
        "meta_key": meta_key,
        "file_sha": sha,
        "content_hash": chash,
        "version_id_provisional": vid,
        "action": "ingest",
        "doc_status": "final",
    }


def _ver(deps: h.Deps, vid: str, chash: str, **attrs: Any) -> None:
    item = {
        "PK": PK,
        "SK": "VER#" + vid + "#" + chash,
        "version_id": vid,
        "content_hash": chash,
        **attrs,
    }
    deps.registry.transact([{"Put": {"Item": item}}])


def _event(item: dict[str, Any], group: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {"item": item, "ingest_run_id": RUN, "group": group or [item]}


def test_parse_writes_outputs_review_and_summary(deps: h.Deps) -> None:
    # no date in the file: the version stays on the collection date -> review collection_basis
    item = _put_raw(deps, fx.LAW_XML_UNDATED, "xml", chash="c1")
    _ver(deps, "2026-12-10", "c1", file_sha=item["file_sha"])
    out = h.run(_event(item), deps)
    assert set(out) == set(h.SUMMARY_KEYS)
    assert out["status"] == "review"
    assert out["review_kinds"] == ["collection_basis"]
    assert out["registry_sk"] == "VER#2026-12-10#c1"
    assert out["version_id"] == "2026-12-10"
    assert out["version_basis"] == "collection"
    assert out["version_label"] == "제20001호"
    assert out["clause_count"] == 2
    assert out["method"] == "law_kr"  # Q07: glue tells `baseline` results apart
    prefix = out["parsed_prefix"]
    assert (
        prefix
        == "parsed/LAW/LAW-VIRTUAL-ACT/" + item["file_sha"] + "/" + out["parser_version"] + "/"
    )
    for name in ("blocks", "clauses", "report"):
        doc = json.loads(deps.store.get(prefix + name + ".json"))
        assert not pipeline.schema_errors(name + ".schema.json", doc)
    review = deps.store.get(
        "staging/review/run_id=" + RUN + "/" + DOC + "." + item["file_sha"] + ".jsonl"
    )
    lines = [json.loads(x) for x in review.decode().splitlines()]
    assert [ln["kind"] for ln in lines] == ["collection_basis"]
    # step 1: the report exists -> same summary without parsing again
    again = h.run(_event(item), deps)
    assert again == out


def test_final_dates_replace_the_provisional_version(deps: h.Deps) -> None:
    # collect stored the version under its provisional SK; parse reads the API dates (06 10.2
    # basis 1) and confirms version_id = 시행일자. The SK is not rewritten (06 7.2).
    item = _put_raw(deps, fx.LAW_XML, "xml", chash="c1")
    _ver(deps, "2026-12-10", "c1", file_sha=item["file_sha"])
    out = h.run(_event(item), deps)
    assert out["status"] == "ok"
    assert out["review_kinds"] == []
    assert out["registry_sk"] == "VER#2026-12-10#c1"
    assert (out["version_id"], out["version_basis"]) == ("2024-07-01", "effective")
    assert (out["published_at"], out["effective_at"]) == ("2024-01-05", "2024-07-01")
    assert out["clause_count"] == 10
    clauses = json.loads(deps.store.get(out["parsed_prefix"] + "clauses.json"))
    assert clauses["clauses"][0]["clause_ver_id"].endswith("@2024-07-01")
    assert not deps.store.exists(
        "staging/review/run_id=" + RUN + "/" + DOC + "." + item["file_sha"] + ".jsonl"
    )
    assert h.run(_event(item), deps) == out  # step 1 rebuilds the same dates


def test_skipped_when_ingested_with_the_same_prefix(deps: h.Deps) -> None:
    item = _put_raw(deps, fx.LAW_XML, "xml", chash="c1")
    first = h.run(_event(item), deps)
    assert first["registry_sk"] is None  # no VER# item yet: found by nothing
    _ver(
        deps,
        "2026-12-10",
        "c9",
        file_sha=item["file_sha"],
        ingested_at="t",
        parsed_prefix=first["parsed_prefix"],
        version_basis="collection",
    )
    out = h.run(_event(item), deps)
    assert out["status"] == "skipped"
    assert out["registry_sk"] == "VER#2026-12-10#c9"  # found by file_sha
    _ver(
        deps,
        "2026-12-10",
        "c9",
        file_sha=item["file_sha"],
        ingested_at="t",
        parsed_prefix="parsed/other/",
    )
    rebuilt = h.run(_event(item), deps)  # step 1 from the report of the first run
    assert (rebuilt["status"], rebuilt["version_id"]) == ("ok", "2024-07-01")


def test_force_reprocess_ignores_only_the_skip(deps: h.Deps) -> None:
    """Q09 (07 17.2, D-049): the summary is made again from the immutable parsed/ files."""
    item = _put_raw(deps, fx.LAW_XML, "xml", chash="c1")
    first = h.run(_event(item), deps)
    _ver(
        deps,
        "2026-12-10",
        "c9",
        file_sha=item["file_sha"],
        ingested_at="t",
        parsed_prefix=first["parsed_prefix"],
        version_basis="collection",
    )
    assert h.run(_event(item), deps)["status"] == "skipped"
    report = deps.store.get(first["parsed_prefix"] + "report.json")
    forced = h.run(_event(dict(item, force_reprocess=True)), deps)
    assert (forced["status"], forced["version_id"]) == ("ok", "2024-07-01")
    assert forced["registry_sk"] == "VER#2026-12-10#c9"
    assert deps.store.get(first["parsed_prefix"] + "report.json") == report  # not rewritten
    assert h.run(_event(dict(item, force_reprocess=False)), deps)["status"] == "skipped"


def test_same_date_numbers_with_registry_and_earlier_batch_items(
    deps: h.Deps, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        pipeline,
        "identify_dates",
        lambda *a, **k: DateResult(
            effective_date="2024-07-01", version_basis="effective", repealed_date="2030-01-01"
        ),
    )
    _ver(deps, "2024-07-01", "old", ingested_at="t", s3_key="raw/x.xml", version_ord=20240701001)
    first = _put_raw(deps, fx.LAW_XML, "xml", chash="c1", vid="2024-07-01.r2")
    second = _put_raw(
        deps,
        fx.LAW_XML.replace(b"3\xeb\x85\x84\xea\xb0\x84", b"5\xeb\x85\x84\xea\xb0\x84"),
        "xml",
        chash="c2",
        vid="2024-07-01.r3",
    )
    _ver(deps, "2024-07-01.r2", "c1", file_sha=first["file_sha"])
    group = [first, second]
    a = h.run(_event(first, group), deps)
    b = h.run(_event(second, group), deps)
    assert a["version_id"] == "2024-07-01.r2"
    assert b["version_id"] == "2024-07-01.r3"
    assert a["repealed_date"] == "2030-01-01"
    assert a["status"] == "ok"


def test_format_changed_and_failed_version(deps: h.Deps) -> None:
    _ver(
        deps, "2020-01-01", "old", ingested_at="t", s3_key="raw/LAW/x.pdf", version_ord=20200101001
    )
    item = _put_raw(deps, fx.LAW_XML, "xml", chash="c1")
    out = h.run(_event(item), deps)
    assert "format_changed" in out["review_kinds"]
    bad = _put_raw(deps, b"PK\x03\x04broken", "hwpx", chash="c2")
    out = h.run(_event(bad), deps)
    assert out["status"] == "failed"
    assert not deps.store.exists(out["parsed_prefix"] + "clauses.json")
    assert deps.store.exists(out["parsed_prefix"] + "report.json")
    assert h.run(_event(bad), deps)["status"] == "failed"  # rebuilt from the report


def test_errors(deps: h.Deps) -> None:
    item = _put_raw(deps, fx.LAW_XML, "xml", chash="c1")
    with pytest.raises(ConfigError, match="belongs"):
        h.run(_event({**item, "doc_id": "LAW-PHARM-ACT", "source": "MFDS"}), deps)
    deps.store.put(item["meta_key"], json.dumps({"fetched_at": "2026-12-10T01:02:03"}).encode())
    with pytest.raises(ConfigError, match="time zone"):
        h.run(_event(item), deps)


def test_from_env_needs_adapters(monkeypatch: pytest.MonkeyPatch) -> None:
    class Rt:
        registry = None
        object_store = None

    monkeypatch.setattr(h.ports, "runtime", lambda: Rt())
    with pytest.raises(ConfigError):
        h.from_env()

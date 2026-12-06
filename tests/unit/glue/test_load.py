"""glue/load.py orchestration on fakes (07-parse-ingest-kb.md 9 steps 1~8, D-044)."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any, Optional

import pytest

from glue import abox_load as A
from glue import curated_build as C
from glue import doc_load as D
from glue import load as L
from rqa_common import s3keys
from rqa_common.adapters.fake import FakeObjectStore, FakeRegistry
from rqa_common.errors import ConfigError, InvalidError
from tests.unit.glue.memsql import MemSql
from tests.unit.glue.temporal import STABILITY, load, version_doc
from tests.unit.helpers import REPO_ROOT

pytestmark = pytest.mark.py39

RUN = "ingest-2026-12-10"
MANIFEST = "manifests/collect-2026-12-10.json"
LIMITS = D.LoadLimits()


class World:
    """S3 + registry + SQL fakes holding the time fixtures as parsed versions."""

    def __init__(self) -> None:
        self.store = FakeObjectStore()
        self.registry = FakeRegistry()
        self.sql = MemSql()
        self.results: list[list[dict[str, Any]]] = []
        self.items: list[dict[str, Any]] = []

    def version(
        self,
        name: str,
        ver: str,
        *,
        previous: bool = False,
        status: str = "ok",
        kinds: Any = (),
        method: Optional[str] = None,
    ) -> dict[str, Any]:
        fx = load(name)
        v = version_doc(fx, ver)
        d = fx["doc"]
        pk = L.doc_pk(d["source"], d["doc_id"])
        cf = {
            "schema_version": "1.0",
            "doc_id": d["doc_id"],
            "version_id": v.version_id,
            "file_sha": v.file_sha,
            "parser_version": v.parser_version,
            "method": v.method,
            "clauses": v.clauses,
        }
        self.store.put(v.parsed_prefix + "clauses.json", json.dumps(cf).encode("utf-8"))
        item = {
            "PK": pk,
            "SK": v.registry_sk,
            "source": d["source"],
            "doc_id": d["doc_id"],
            "version_id": v.version_id,
            "version_basis": v.version_basis,
            "doc_status": v.doc_status,
            "status": "NEW",
            "url": v.source_url,
            "trust": "web_official",
            "file_sha": v.file_sha,
            "content_hash": "c" * 64,
            "published_at": v.published_at or "",
        }
        if previous:
            item.update(
                parsed_prefix=v.parsed_prefix,
                effective_at=v.effective_at or "",
                repealed_date=v.repealed_date or "",
            )
        self.registry.put(item)
        self.registry.put({"PK": pk, "SK": "DOC", "title": d["title"], "source_keys": ["S-1"]})
        summary = {
            "doc_id": d["doc_id"],
            "source": d["source"],
            "file_sha": v.file_sha,
            "registry_sk": v.registry_sk,
            "version_id": v.version_id,
            "version_basis": v.version_basis,
            "version_label": v.version_label,
            "published_at": v.published_at,
            "effective_at": v.effective_at,
            "repealed_date": v.repealed_date,
            "doc_status": v.doc_status,
            "parsed_prefix": v.parsed_prefix,
            "parser_version": v.parser_version,
            "clause_count": len(v.clauses),
            "status": status,
            "review_kinds": list(kinds),
        }
        if method is not None:  # parse summary `method` (Q07, D-126)
            summary["method"] = method
        if not previous:
            self.results.append([summary])
            self.items.append(
                {
                    "source": d["source"],
                    "doc_id": d["doc_id"],
                    "action": "ingest",
                    "s3_key": "raw/x",
                    "file_sha": v.file_sha,
                    "kind": "regulation",
                    "title": d["title"],
                    "doc_type": d["doc_type"],
                    "lang": d.get("lang"),
                    "issuer": d.get("issuer"),
                    "url": v.source_url,
                }
            )
        return summary

    def seal(self, extra_results: Optional[list[Any]] = None) -> None:
        results = self.results + list(extra_results or [])
        key = s3keys.staging_prefix("parse", RUN) + "results.json"
        self.store.put(key, json.dumps(results).encode("utf-8"))
        manifest = {"schema_version": "1.1", "run_id": "collect-2026-12-10", "trigger": "manual"}
        page = {"doc_id": "X-PAGE", "kind": "list_page"}
        manifest["items"] = [*self.items, page]  # type: ignore[list-item]
        self.store.put(MANIFEST, json.dumps(manifest).encode("utf-8"))

    def deps(self, limits: D.LoadLimits = LIMITS) -> L.Deps:
        from datetime import datetime, timezone

        return L.Deps(
            store=self.store,
            registry=self.registry,
            sql=self.sql,
            limits=limits,
            stability=STABILITY,
            now=lambda: datetime(2026, 12, 10, 3, 0, 0, tzinfo=timezone.utc),
        )

    def run(self, dry_run: bool = False, limits: D.LoadLimits = LIMITS) -> dict[str, Any]:
        args = L.Args(run_id=RUN, manifest_key=MANIFEST, dry_run=dry_run)
        return L.run(args, self.deps(limits))

    def json(self, key: str) -> Any:
        return json.loads(self.store.get(key))


def test_full_run_writes_every_output() -> None:
    w = World()
    for ver in ("v1", "v2", "v3"):
        w.version("insert_middle", ver)
    w.version("draft", "v1")
    w.version("draft", "v2")
    w.seal()
    s = w.run()
    assert set(s) >= set(L.empty_summary())
    assert s["failed_docs"] == []
    assert s["n_versions"] == 5
    assert len(s["loaded"]) == 5
    assert s["n_clauses_upserted"] == 2 + 2 + 2 + 1 + 1
    assert s["kb_changed"] == s["kb_files_written"] == 16
    assert s["header_version"] == "h1"
    assert w.json(s3keys.staging_prefix("load", RUN) + "summary.json") == s
    presence = w.json(s3keys.PRESENCE_KEY)
    assert presence["run_id"] == RUN
    assert presence["generated_at"] == "2026-12-10T03:00:00Z"
    pk = "DOC#MFDS#KGT-INSERT"
    v1 = w.registry.query(pk, "VER#2024")[0]
    assert (v1["version_ord"], v1["valid_to"], v1["window_state"]) == (
        20240101001,
        20250101,
        "closed",
    )
    assert v1["valid_from_basis"] == "effective"
    assert v1["parsed_prefix"].startswith("parsed/MFDS/KGT-INSERT/")
    latest = w.registry.get(pk, "LATEST")
    assert latest is not None
    assert (latest["version_id"], latest["doc_status"], latest["run_id"]) == (
        "2026-01-01",
        "final",
        RUN,
    )
    assert latest["content_hash"] == "c" * 64
    doc = w.registry.get(pk, "DOC")
    assert doc is not None
    assert (doc["doc_status"], doc["title"]) == ("final", load("insert_middle")["doc"]["title"])
    draft_latest = w.registry.get("DOC#FDA#KGT-DRAFT", "LATEST")
    assert draft_latest is not None
    assert draft_latest["version_id"] == "2025-05-01"  # drafts never become LATEST
    assert w.sql.transactions == 2


def test_repealed_document_is_withdrawn_in_doc_and_latest() -> None:
    w = World()
    fx = load("repealed")
    for ver in fx["runs"][-1]:
        w.version("repealed", ver)
    w.seal()
    w.run()
    pk = "DOC#" + fx["doc"]["source"] + "#" + fx["doc"]["doc_id"]
    latest, doc = w.registry.get(pk, "LATEST"), w.registry.get(pk, "DOC")
    assert latest is not None
    assert doc is not None
    assert latest["doc_status"] == doc["doc_status"] == "withdrawn"
    assert {v["doc_status"] for v in w.registry.query(pk, "VER#")} == {"final"}


def test_held_failed_and_skipped_results() -> None:
    w = World()
    w.version("insert_middle", "v1")
    held = w.version("late_clause", "v1", kinds=["rules_mismatch"])
    w.version("reparse", "v1", status="skipped")
    failed = {"status": "failed", "doc_id": "KGT-FAILED", "file_sha": "f" * 64}
    w.seal([[failed]])
    s = w.run()
    assert s["n_held"] == 1
    assert s["held"][0]["registry_sk"] == held["registry_sk"]
    assert s["held"][0]["reason"] == "rules_mismatch"
    assert [d["sk"] for d in s["loaded"]] == [w.results[0][0]["registry_sk"]]
    reviews = w.sql.reviews()
    assert [(r["kind"], r["reason"], r["doc_id"]) for r in reviews] == [
        ("parse_below", "parse_failed", "KGT-FAILED")
    ]
    assert reviews[0]["payload"]["target"] == "KGT-FAILED#" + "f" * 64


def test_baseline_fallback_is_loaded_not_held() -> None:
    # Q07 (07 15, D-040): `rules_mismatch` + summary method baseline -> loaded, not in held[]
    w = World()
    base = w.version(
        "insert_middle", "v1", status="review", kinds=["rules_mismatch"], method="baseline"
    )
    held = w.version("late_clause", "v1", kinds=["rules_mismatch"], method="numbered")
    w.seal()
    s = w.run()
    assert s["n_held"] == 1
    assert s["held"][0]["registry_sk"] == held["registry_sk"]
    assert [d["sk"] for d in s["loaded"]] == [base["registry_sk"]]


def test_is_held_rules() -> None:
    drop = {"status": "ok", "review_kinds": ["rules_mismatch"]}
    assert L.is_held(drop)
    assert L.is_held(dict(drop, method="whole"))
    assert not L.is_held(dict(drop, method="baseline"))
    assert not L.is_held({"status": "failed", "review_kinds": ["rules_mismatch"]})
    assert not L.is_held({"status": "review", "review_kinds": ["coverage"], "method": "baseline"})
    assert L.is_loadable(dict(drop, method="baseline", doc_status="final"))
    assert not L.is_loadable(drop)


def test_staged_review_lines_go_in_the_document_transaction() -> None:
    w = World()
    w.version("insert_middle", "v1")
    w.seal()
    line = D.review_line(
        kind="parse_below", reason="coverage", run_id=RUN, doc_id="KGT-INSERT", target="KGT-INSERT"
    )
    other = dict(line, id="rv-other", doc_id="KGT-OTHER")
    body = (json.dumps(line) + "\n" + json.dumps(other) + "\n\n").encode("utf-8")
    w.store.put(s3keys.staging_prefix("review", RUN) + "KGT-INSERT.a.jsonl", body)
    w.store.put(s3keys.staging_prefix("review", RUN) + "notes.txt", b"ignored")
    w.run()
    assert sorted(r["id"] for r in w.sql.reviews()) == sorted([line["id"], "rv-other"])
    assert w.sql.transactions == 2  # the document + the leftover lines of KGT-OTHER


def test_collect_review_lines_are_loaded_once_per_line() -> None:
    """Q15 (06 14.2, D-170): staging/crawl/run_id=*/review.jsonl -> review.item (ON CONFLICT)."""
    w = World()
    w.version("insert_middle", "v1")
    w.seal()
    held: dict[str, Any] = {"id": "rv-held1", "kind": "same_label_changed"}
    held.update(reason="same_label_held", doc_id="FDA-Q7", run_id="collect-2026-12-09")
    held["payload"] = {"file_sha": "a"}
    hub = dict(held, id="rv-hub1", kind="hub_mapping_missing", reason="hub_mapping_missing")
    older = s3keys.staging_prefix("crawl", "collect-2026-12-09") + "review.jsonl"
    w.store.put(older, (json.dumps(held) + "\n\n" + "{not json\n").encode("utf-8"))
    w.store.put(older.replace("12-09", "12-10"), (json.dumps(hub) + "\n" + "{}\n").encode("utf-8"))
    w.store.put(s3keys.staging_prefix("crawl", "collect-2026-12-10") + "summary.json", b"{}")
    s = w.run()
    assert (s["n_collect_review"], s["collect_review_bad"]) == (2, 2)
    got = {r["id"]: r for r in w.sql.reviews()}
    assert set(got) == {"rv-held1", "rv-hub1"}
    assert got["rv-held1"]["run_id"] == "collect-2026-12-09"
    assert got["rv-held1"]["payload"] == {"file_sha": "a"}
    assert "ON CONFLICT (id) DO NOTHING" in D.REVIEW_INSERT_SQL


def test_no_collect_review_files() -> None:
    lines, bad = L.read_collect_reviews(World().store)
    assert (lines, bad) == ([], 0)


def test_dry_run_writes_only_the_plan() -> None:
    w = World()
    w.version("insert_middle", "v1")
    w.version("insert_middle", "v3")
    w.seal()
    before = w.registry.query("DOC#MFDS#KGT-INSERT", "VER#")
    out = w.run(dry_run=True)
    plan = w.json(s3keys.staging_prefix("load", RUN) + "plan.json")
    assert plan == out
    doc = plan["docs"]["KGT-INSERT"]
    assert (doc["upsert"], doc["unchanged"], doc["kb_write"], doc["kb_delete"]) == (4, 0, 8, 0)
    assert doc["closed"] == {"clauses": 0, "nodes": 0, "edges": 0}
    assert w.sql.batches == []
    assert list(w.store.list("curated/")) == []
    assert not w.store.exists(s3keys.PRESENCE_KEY)
    assert w.registry.query("DOC#MFDS#KGT-INSERT", "VER#") == before


def test_previous_versions_come_from_the_registry() -> None:
    w = World()
    w.version("insert_middle", "v1", previous=True)
    w.version("insert_middle", "v3", previous=True)
    w.version("insert_middle", "v2")
    w.seal()
    s = w.run()
    assert s["n_versions"] == 1
    sups = [r for r in w.sql.rows(A.EDGE_UPSERT_SQL) if r["label"] == "SUPERSEDES"]
    pairs = {(r["props"]["to_ver"], r["props"]["from_ver"]) for r in sups}
    assert ("2025-01-01", "2024-01-01") in pairs
    v1 = w.registry.query("DOC#MFDS#KGT-INSERT", "VER#2024")[0]
    assert v1["valid_to"] == 20250101  # the old version's window is shortened in the registry
    assert s["no_close"] == []


def test_unreadable_old_version_skips_closing() -> None:
    w = World()
    w.version("insert_middle", "v1", previous=True)
    w.version("insert_middle", "v3")
    gone = version_doc(load("insert_middle"), "v1").parsed_prefix + "clauses.json"
    w.store.delete(gone)
    w.seal()
    s = w.run()
    assert s["no_close"] == [{"doc_id": "KGT-INSERT", "reason": "clauses_unreadable"}]
    assert not [e for e in w.sql.executes if "UPDATE" in e[0]]


def test_close_guard_makes_a_review_and_keeps_rows() -> None:
    w = World()
    w.version("insert_middle", "v1")
    w.seal()
    stale = [
        {
            "clause_ver_id": "MFDS/KGT-INSERT/제" + str(i) + "조@2023-01-01",
            "doc_status": "final",
            "fp": "x",
        }
        for i in range(5, 9)
    ]
    w.sql.stored["KGT-INSERT"] = stale
    s = w.run()
    assert s["no_close"] == [{"doc_id": "KGT-INSERT", "reason": "close_guard"}]
    assert s["n_clauses_invalidated"] == 0
    (review,) = w.sql.reviews()
    assert (review["kind"], review["reason"]) == ("rules_mismatch", "close_guard")
    assert review["evidence"].startswith("meta 4/4")


def test_failing_document_does_not_stop_the_run() -> None:
    w = World()
    w.version("insert_middle", "v1")
    w.version("draft", "v1")
    w.store.delete(version_doc(load("draft"), "v1").parsed_prefix + "clauses.json")
    w.seal()
    s = w.run()
    assert [d["doc_id"] for d in s["failed_docs"]] == ["KGT-DRAFT"]
    assert s["failed_docs"][0]["reason"].startswith("NotFoundError")
    assert [d["pk"] for d in s["loaded"]] == ["DOC#MFDS#KGT-INSERT"]


def test_tbox_and_invariant_problems_hold_the_document(monkeypatch: pytest.MonkeyPatch) -> None:
    w = World()
    w.version("insert_middle", "v1")
    w.seal()
    real = D.build_lists

    def broken(*a: Any, **k: Any) -> D.DocLists:
        lists = real(*a, **k)
        lists.tbox = ["dangling edge E:x"]
        return lists

    monkeypatch.setattr(D, "build_lists", broken)
    s = w.run()
    assert s["failed_docs"][0]["reason"] == "tbox_violation: dangling edge E:x"
    assert [r["kind"] for r in w.sql.reviews()] == ["tbox_violation"]
    w2 = World()
    w2.version("insert_middle", "v1")
    w2.seal()

    def unequal(*a: Any, **k: Any) -> D.DocLists:
        lists = real(*a, **k)
        lists.problems = ["clause windows overlap: K"]
        return lists

    monkeypatch.setattr(D, "build_lists", unequal)
    s2 = w2.run()
    assert s2["failed_docs"][0]["reason"] == "invariants: clause windows overlap: K"
    assert s2["loaded"] == []


def test_parse_args() -> None:
    a = L.parse_args(
        [
            "--run_id",
            RUN,
            "--manifest_key",
            MANIFEST,
            "--job-bookmark-option",
            "x",
            "--dry_run",
            "True",
        ]
    )
    assert (a.run_id, a.dry_run, a.kb_prefix) == (RUN, True, "curated/kb/")
    assert not L.parse_args(["--run_id", RUN, "--manifest_key", MANIFEST]).dry_run
    with pytest.raises(InvalidError, match="kb_prefix"):
        L.parse_args(["--run_id", RUN, "--manifest_key", MANIFEST, "--kb_prefix", "other/"])
    with pytest.raises(InvalidError):
        L.parse_args(["--run_id", "../x", "--manifest_key", MANIFEST])


def test_version_ord_and_update_op() -> None:
    assert L.version_ord("2024-08-01") == 20240801001
    assert L.version_ord("2024-08-01.r12") == 20240801012
    op = L.update_op("P", "S", {"status": 1, "url": "u"}, ["gone"])
    assert op["Update"]["UpdateExpression"] == "SET #s0 = :v0, #s1 = :v1 REMOVE #r0"
    assert op["Update"]["ExpressionAttributeNames"] == {
        "#s0": "status",
        "#s1": "url",
        "#r0": "gone",
    }


def test_bundle_root_from_the_zip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RQA_BUNDLE_ROOT", "")  # empty = unset; restored after the test
    monkeypatch.chdir(tmp_path)
    bundle = tmp_path / "rqa_glue.zip"
    with zipfile.ZipFile(bundle, "w") as zf:
        zf.writestr("glue/__init__.py", "")
        zf.writestr("config/thresholds.yaml", "load:\n  batch_rows: 7\n")
        zf.writestr("config/clause_rules.yaml", "methods:\n  law_kr: {key_stability: stable}\n")
    other = tmp_path / "other.zip"
    with zipfile.ZipFile(other, "w") as zf:
        zf.writestr("x.py", "")
    root = L.ensure_bundle_root([str(tmp_path / "missing.zip"), str(other), str(bundle)])
    assert (root / "config" / "thresholds.yaml").read_text() == "load:\n  batch_rows: 7\n"
    assert L.key_stability_rules() == {"law_kr": "stable"}
    monkeypatch.setenv("RQA_BUNDLE_ROOT", "")
    with pytest.raises(ConfigError, match="config/ not found"):
        L.ensure_bundle_root([str(other)])
    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as zf:
        zf.writestr("config/thresholds.yaml", "")
        zf.writestr("config/../../escape.yaml", "")
    with pytest.raises(ConfigError, match="unsafe path"):
        L.ensure_bundle_root([str(evil)])


def test_repo_rules_and_limits_and_main(capsys: pytest.CaptureFixture[str]) -> None:
    from rqa_common import config

    rules = L.key_stability_rules()
    assert rules["law_kr"] == "stable"
    assert rules["numbered"] == "positional"
    limits = D.LoadLimits.from_thresholds(config.thresholds())
    assert limits == D.LoadLimits()
    assert L.ensure_bundle_root() == REPO_ROOT
    w = World()
    w.version("insert_middle", "v1")
    w.seal()
    assert L.main(["--run_id", RUN, "--manifest_key", MANIFEST], deps=w.deps()) == 0
    assert json.loads(capsys.readouterr().out) == {"run_id": RUN, "stage": "all", "failed_docs": 0}


# --- Q08: Map B rows, verdict, split jobs (07 16, D-127 · D-129) ---------------------------------


def put_change(w: World, data: Any) -> None:
    key = s3keys.staging_prefix("change", RUN) + str(data.get("doc_id")) + ".json"
    w.store.put(key, json.dumps(data).encode("utf-8"))


def shifted_world() -> World:
    from tests.unit.glue.test_change_load import shifted_doc

    w = World()
    w.version("shifted", "v1")
    w.version("shifted", "v2")
    w.version("insert_middle", "v1")
    w.version("insert_middle", "v2")
    w.version("draft", "v1")
    failed = {"status": "failed", "doc_id": "KGT-FAILED", "file_sha": "f" * 64}
    w.seal([[failed]])
    put_change(w, shifted_doc())
    return w


def test_map_b_rows_verdict_and_pair_links() -> None:
    from glue import change_load as CH

    w = shifted_world()
    s = w.run()
    assert s["failed_docs"] == []
    assert s["n_changes"] == 7
    rows = w.sql.rows(CH.UPSERT_SQL)
    assert len(rows) == 7
    assert {r["doc_id"] for r in rows} == {"KGT-SHIFT"}
    assert {r["run_id"] for r in rows} == {RUN}
    (rev,) = s["revisions"]
    assert (rev["doc_id"], rev["version_id"], rev["status"]) == (
        "KGT-SHIFT",
        "2026-05-01",
        "REVISED",
    )
    v2 = w.registry.get("DOC#MFDS#KGT-SHIFT", rev["registry_sk"])
    assert v2 is not None
    assert v2["status"] == "REVISED"
    assert v2["revision_counts"] == {"substantive": 4, "editorial": 3, "unclassified": 1}
    sups = [
        r
        for r in w.sql.rows(A.EDGE_UPSERT_SQL)
        if r["label"] == "SUPERSEDES" and r["props"]["doc_id"] == "KGT-SHIFT"
    ]
    by_src = {r["src"].split("/")[-1]: r for r in sups}
    assert len(by_src) == len(sups) == 6  # one outgoing SUPERSEDES per new clause
    assert by_src["1.6@2026-05-01"]["evidence"] == "rule:similarity"
    assert by_src["1.6@2026-05-01"]["dst"].endswith("/1.5@2024-05-01")
    assert by_src["1.6@2026-05-01"]["confidence"] == 0.75
    assert {by_src["1." + str(i) + "@2026-05-01"]["confidence"] for i in range(1, 6)} == {0.6}
    # insert_middle v1 -> v2 was not compared in this run: reported, no verdict
    assert s["compare_missing"] == [
        {"doc_id": "KGT-INSERT", "from_ver": "2024-01-01", "to_ver": "2025-01-01"}
    ]
    assert s["compare_stale"] == []


def test_broken_or_stale_change_files() -> None:
    from tests.unit.glue.test_change_load import shifted_doc

    w = World()
    w.version("shifted", "v1")
    w.version("shifted", "v2")
    w.seal()
    bad = shifted_doc()
    bad["pairs"][0]["rows"][0]["change_type"] = "moved"
    put_change(w, bad)
    s = w.run()
    assert s["failed_docs"][0]["reason"].startswith("InvalidError: clause_change change_type")
    w2 = World()
    w2.version("shifted", "v1")
    w2.version("shifted", "v2")
    w2.seal()
    put_change(w2, dict(shifted_doc(), pairs=[{"from_ver": "2020-01-01", "to_ver": "2026-05-01"}]))
    s2 = w2.run()
    assert s2["compare_stale"] == [
        {"doc_id": "KGT-SHIFT", "from_ver": "2020-01-01", "to_ver": "2026-05-01"}
    ]
    assert s2["revisions"] == []


def test_dry_run_shows_changes_and_verdicts() -> None:
    w = shifted_world()
    plan = w.run(dry_run=True)["docs"]["KGT-SHIFT"]
    assert plan["changes"] == 7
    assert list(plan["verdicts"].values()) == ["REVISED"]
    assert w.sql.batches == []


def _state(w: World) -> dict[str, Any]:
    objects = {k: w.store.get(k) for k in sorted(w.store.list("")) if not k.startswith("staging/")}
    objects.pop(s3keys.PRESENCE_KEY)  # generated_at is the same; checked below anyway
    return {
        "summary": w.json(s3keys.staging_prefix("load", RUN) + "summary.json"),
        "objects": objects,
        "presence": w.json(s3keys.PRESENCE_KEY),
        "registry": sorted(json.dumps(i, sort_keys=True) for i in w.registry._items.values()),
        "sql": sorted(json.dumps(b, sort_keys=True, default=str) for b in w.sql.batches),
    }


def test_split_jobs_give_the_same_result_as_rqa_load() -> None:
    """PI-13 evidence: abox-load then curated-build = `rqa-load` (the 1st-phase single job):
    the summary.json fingerprints and every output are equal (07 16, D-129)."""
    one, two = shifted_world(), shifted_world()
    one.run()
    abox = L.run(L.Args(run_id=RUN, manifest_key=MANIFEST, stage="abox"), two.deps())
    assert set(abox) == {"run_id", "summary", "docs"}
    assert [d["doc_id"] for d in abox["docs"]] == ["KGT-DRAFT", "KGT-INSERT", "KGT-SHIFT"]
    assert not two.store.exists(s3keys.staging_prefix("load", RUN) + "summary.json")
    assert list(two.store.list("curated/")) == []  # abox writes no curated object
    L.run(L.Args(run_id=RUN, manifest_key=MANIFEST, stage="curated"), two.deps())
    a, b = _state(one), _state(two)
    assert a["summary"]["fingerprints"] == b["summary"]["fingerprints"]
    assert set(a["summary"]["fingerprints"]) == {"KGT-DRAFT", "KGT-INSERT", "KGT-SHIFT"}
    fp = a["summary"]["fingerprints"]["KGT-SHIFT"]
    assert fp["n_clauses"] == 12
    assert len(fp["content_hash"]) == len(fp["file_sha"]) == 64
    assert a == b


def test_fingerprint_follows_the_curated_content() -> None:
    from tests.unit.glue.temporal import plan_for

    plan = plan_for("shifted")
    files = C.build_files(plan)
    fp = L.fingerprint(plan, files)
    assert fp["file_sha"] == plan.finals()[-1].file_sha
    assert L.fingerprint(plan, list(reversed(files))) == fp  # order does not matter
    changed = [C.CuratedFile(files[0].key, b"x", "text/plain", files[0].clause_ver_id), *files[1:]]
    assert L.fingerprint(plan, changed)["content_hash"] != fp["content_hash"]


def test_curated_stage_errors() -> None:
    from rqa_common.errors import NotFoundError

    w = shifted_world()
    with pytest.raises(NotFoundError):
        L.run(L.Args(run_id=RUN, manifest_key=MANIFEST, stage="curated"), w.deps())
    other = {"run_id": "ingest-2026-12-11", "summary": {}, "docs": []}
    w.store.put(L.abox_key(RUN), json.dumps(other).encode("utf-8"))
    with pytest.raises(InvalidError, match="another run"):
        L.run(L.Args(run_id=RUN, manifest_key=MANIFEST, stage="curated"), w.deps())
    handoff = {
        "run_id": RUN,
        "summary": {"n_review": 3},
        "docs": [{"doc_id": "KGT-GONE", "pk": "DOC#MFDS#KGT-GONE", "this_run": ["VER#x"]}],
    }
    w.store.put(L.abox_key(RUN), json.dumps(handoff).encode("utf-8"))
    s = L.run(L.Args(run_id=RUN, manifest_key=MANIFEST, stage="curated"), w.deps())
    assert s["n_review"] == 3
    assert [d["doc_id"] for d in s["failed_docs"]] == ["KGT-GONE"]
    assert s["loaded"] == []


def test_stage_arguments(capsys: pytest.CaptureFixture[str]) -> None:
    base = ["--run_id", RUN, "--manifest_key", MANIFEST]
    assert L.parse_args(base).stage == "all"
    assert L.parse_args([*base, "--stage", "abox", "--dry_run", "true"]).stage == "abox"
    with pytest.raises(InvalidError, match="--stage"):
        L.parse_args([*base, "--stage", "kg"])
    with pytest.raises(InvalidError, match="dry_run"):
        L.parse_args([*base, "--stage", "curated", "--dry_run", "true"])
    w = shifted_world()
    assert L.main([*base, "--stage", "abox"], deps=w.deps()) == 0
    assert json.loads(capsys.readouterr().out) == {"run_id": RUN, "stage": "abox", "failed_docs": 0}

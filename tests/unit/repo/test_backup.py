"""scripts/ops/backup.py (make export / restore, 13-infra-security-ops.md 6.7) on fakes.

The pg test runs the Aurora part on the local PostgreSQL of `make test-pg`: rows go out as
`to_jsonb` text and come back with the same types.
"""

from __future__ import annotations

import csv
import importlib.util
import io
import json
import re
import sys
from collections.abc import Iterator, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

from rqa_common.adapters.fake import FakeObjectStore
from rqa_common.errors import InvalidError
from tests.unit.helpers import REPO_ROOT

EXPORT_ID = "export-20261206-120000"


def _script() -> Any:
    spec = importlib.util.spec_from_file_location("backup", REPO_ROOT / "scripts/ops/backup.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["backup"] = module
    spec.loader.exec_module(module)
    return module


B = _script()


class FakeTable:
    def __init__(self, items: Sequence[Mapping[str, Any]] = ()) -> None:
        self.items = [dict(i) for i in items]
        self.batches: list[int] = []

    def scan(self) -> Iterator[dict[str, Any]]:
        return iter(list(self.items))

    def put_batch(self, items: Sequence[Mapping[str, Any]]) -> None:
        assert len(items) <= 25
        self.batches.append(len(items))
        self.items += [dict(i) for i in items]


class FakeAurora:
    """Understands the 3 statement forms of backup.py; rows are kept as JSON text per table."""

    def __init__(self, tables: Mapping[str, list[str]] | None = None) -> None:
        self.tables: dict[str, list[str]] = {t: [] for t, _ in B.AURORA_TABLES}
        self.tables.update({k: list(v) for k, v in (tables or {}).items()})

    def query(self, sql: str, params: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
        m = re.match(r"SELECT to_jsonb\(t\)::text AS row FROM (\S+) t ORDER BY", sql)
        if m:
            p = dict(params or {})
            rows = self.tables[m.group(1)][p["_offset"] : p["_offset"] + p["_limit"]]
            return [{"row": r} for r in rows]
        m = re.match(r"SELECT count\(\*\) AS n FROM (\S+)$", sql)
        if m:
            return [{"n": len(self.tables[m.group(1)])}]
        raise AssertionError("unexpected SQL " + sql)

    def execute(self, sql: str, params: Mapping[str, Any] | None = None) -> int:
        raise AssertionError("unexpected execute")

    def batch(self, sql: str, param_sets: Sequence[Mapping[str, Any]], chunk: int = 500) -> int:
        m = re.match(r"INSERT INTO (\S+) SELECT \* FROM jsonb_populate_record", sql)
        assert m, sql
        assert sql.endswith("ON CONFLICT DO NOTHING")
        self.tables[m.group(1)] += [str(p["row"]) for p in param_sets]
        return len(param_sets)


def _source() -> Any:
    store = FakeObjectStore()
    store.put("raw/law/doc-a/x.xml", b"<x/>")
    store.put("parsed/doc-a/2026-01-01/p1/clauses.json", b"{}")
    store.put("curated/kb/doc-a/a1.txt", "본문".encode())
    store.put("staging/load/run_id=ingest-2026-12-07/summary.json", b"{}")  # not exported
    items = [
        {"pk": {"S": "DOC#LAW#doc-a"}, "sk": {"S": "LATEST"}, "n": {"N": "3"}},
        {"pk": {"S": "DOC#LAW#doc-b"}, "sk": {"S": "VER#1"}, "blob": {"B": b"\x00\x01"}},
        {
            "pk": {"S": "LOCK#INGEST"},
            "sk": {"S": "LOCK"},
            "m": {"M": {"l": {"L": [{"BS": [b"z"]}, {"BOOL": True}]}}},
        },
    ]
    rows = [json.dumps({"id": "n" + str(i), "props": {"k": i}}) for i in range(450)]
    aurora = FakeAurora({"kg.node": rows, "review.item": ['{"id": "rv-1"}']})
    return B.Sources(store, FakeTable(items), aurora)


def test_export_then_restore_round_trip(tmp_path: Path) -> None:
    src = _source()
    root = tmp_path / EXPORT_ID
    manifest = B.export_all(src, root, EXPORT_ID, {"bucket": "rqa-data-x", "table": "rqa-registry"})
    counts = manifest["counts"]
    assert counts["s3"]["raw/"] == 1
    assert counts["s3"]["curated/"] == 1
    assert sum(counts["s3"].values()) == 3  # staging/ stays out
    assert counts["registry"] == 3
    assert counts["aurora"]["kg.node"] == 450  # 3 pages of 200
    assert (root / "s3/curated/kb/doc-a/a1.txt").read_text(encoding="utf-8") == "본문"
    assert json.loads((root / "manifest.json").read_text())["export_id"] == EXPORT_ID

    dst = B.Sources(FakeObjectStore(), FakeTable(), FakeAurora())
    result = B.restore_all(dst, root)
    assert B.differences(result) == []
    assert dst.store.get("raw/law/doc-a/x.xml") == b"<x/>"
    assert dst.table.items == src.table.items  # binary attributes come back as bytes
    assert dst.table.batches == [3]
    assert dst.sql.tables["kg.node"] == src.sql.tables["kg.node"]


def test_restore_reports_count_differences(tmp_path: Path) -> None:
    root = tmp_path / EXPORT_ID
    B.export_all(_source(), root, EXPORT_ID, {})
    dst = B.Sources(FakeObjectStore(), FakeTable([{"pk": {"S": "x"}}]), FakeAurora())
    dst.store.put("raw/extra", b"1")
    diff = B.differences(B.restore_all(dst, root))
    assert "s3 raw/: 1 -> 2" in diff
    assert "registry: 3 -> 4" in diff
    result = {
        "expected": {"s3": {}, "registry": 0, "aurora": {"kg.node": 450}},
        "found": {"s3": {}, "registry": 0, "aurora": {"kg.node": 449}},
    }
    assert B.differences(result) == ["aurora kg.node: 450 -> 449"]


def test_export_refuses_existing_export_and_bad_id(tmp_path: Path) -> None:
    root = tmp_path / EXPORT_ID
    B.export_all(_source(), root, EXPORT_ID, {})
    with pytest.raises(InvalidError, match="already exists"):
        B.export_all(_source(), root, EXPORT_ID, {})
    with pytest.raises(InvalidError, match="bad export id"):
        B.export_all(_source(), tmp_path / "x", "export-1", {})


def test_restore_needs_a_manifest(tmp_path: Path) -> None:
    dst = B.Sources(FakeObjectStore(), FakeTable(), FakeAurora())
    with pytest.raises(InvalidError, match=r"no manifest\.json"):
        B.restore_all(dst, tmp_path)
    (tmp_path / "manifest.json").write_text('{"export_id": "x"}')
    with pytest.raises(InvalidError, match="export_id"):
        B.restore_all(dst, tmp_path)


def test_export_dir_stays_outside_the_repo(tmp_path: Path) -> None:
    assert B.export_dir(str(tmp_path / "e"), EXPORT_ID) == (tmp_path / "e").resolve()
    assert B.export_dir(None, EXPORT_ID).name == EXPORT_ID
    for inside in (str(REPO_ROOT), str(REPO_ROOT / "build/export")):
        with pytest.raises(InvalidError, match="outside the repository"):
            B.export_dir(inside, EXPORT_ID)


def test_unsafe_keys_and_table_names(tmp_path: Path) -> None:
    with pytest.raises(InvalidError, match="unsafe object key"):
        B.local_path(tmp_path, "../../etc/passwd")
    with pytest.raises(InvalidError, match="bad table name"):
        B.count_rows(FakeAurora(), "meta.clause; DROP TABLE x")
    when = datetime(2026, 12, 6, 1, 2, 3, tzinfo=timezone.utc)  # noqa: UP017
    assert B.new_export_id(when) == "export-20261206-010203"


# --- Q18 full export into the data bucket (D-156) ------------------------------------------------


def test_export_full_writes_csv_jsonl_registry_and_manifest(tmp_path: Path) -> None:
    src = _source()
    src.sql.tables["review.item"] = [
        json.dumps({"id": "rv-1", "payload": {"a": [1, 2]}, "note": None, "ok": True}),
        json.dumps({"id": "rv-2", "extra": "줄,바꿈\n"}),
    ]
    origin = {"bucket": "rqa-data-x", "table": "rqa-registry"}
    manifest = B.export_full(src, EXPORT_ID, origin)
    prefix = "export/" + EXPORT_ID + "/"
    keys = list(src.store.list(prefix))
    assert prefix + "manifest.json" in keys
    assert prefix + "registry.jsonl" in keys
    for table, _ in B.AURORA_TABLES:
        assert prefix + "aurora/" + table + ".csv" in keys
        assert prefix + "aurora/" + table + ".jsonl" in keys
    assert manifest["kind"] == "full"
    assert manifest["counts"] == {
        "registry": 3,
        "aurora": {t: len(src.sql.tables[t]) for t, _ in B.AURORA_TABLES},
    }
    assert manifest["columns"]["review.item"] == ["extra", "id", "note", "ok", "payload"]
    stored = json.loads(src.store.get(prefix + "manifest.json"))
    assert stored["export_id"] == EXPORT_ID
    text = src.store.get(prefix + "aurora/review.item.csv").decode("utf-8")
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0] == ["extra", "id", "note", "ok", "payload"]
    assert rows[1] == ["", "rv-1", "", "true", '{"a": [1, 2]}']
    assert rows[2][0] == "줄,바꿈\n"  # quoted by csv, read back whole
    nodes = src.store.get(prefix + "aurora/kg.node.csv").decode("utf-8").splitlines()
    assert len(nodes) == 451  # header + 450 rows (3 pages)
    # the jsonl lines are the local export's: a downloaded folder restores with restore_all
    root = tmp_path / EXPORT_ID
    for key in keys:
        target = root / key[len(prefix) :]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(src.store.get(key))
    manifest_local = json.loads((root / "manifest.json").read_text())
    manifest_local["counts"]["s3"] = {}
    (root / "manifest.json").write_text(json.dumps(manifest_local))
    dst = B.Sources(FakeObjectStore(), FakeTable(), FakeAurora())
    found = B.restore_all(dst, root)["found"]
    assert found["registry"] == 3
    assert found["aurora"]["kg.node"] == 450
    assert dst.sql.tables["review.item"] == src.sql.tables["review.item"]


def test_export_full_refuses_a_second_run_and_bad_ids() -> None:
    src = _source()
    B.export_full(src, EXPORT_ID, {})
    with pytest.raises(InvalidError, match="already exists"):
        B.export_full(src, EXPORT_ID, {})
    with pytest.raises(InvalidError, match="bad export id"):
        B.export_full(src, "export-../x", {})
    with pytest.raises(InvalidError, match="bad export id"):
        B.full_key("../raw", "manifest.json")


def test_export_full_of_empty_tables_has_header_only() -> None:
    src = B.Sources(FakeObjectStore(), FakeTable(), FakeAurora())
    manifest = B.export_full(src, EXPORT_ID, {})
    assert manifest["counts"]["registry"] == 0
    assert set(manifest["counts"]["aurora"].values()) == {0}
    key = "export/" + EXPORT_ID + "/aurora/meta.clause.csv"
    assert src.store.get(key) == b"\n"  # no rows: an empty header line
    assert B.rows_csv([]) == (b"\n", [])


# --- pg: the real SQL on a local PostgreSQL -------------------------------------------------------

MIGRATIONS = REPO_ROOT / "db" / "migrations"
USERS = ("rqa_app", "rqa_etl", "rqa_kb", "rqa_logwriter", "rqa_readonly")


def _drop_users(pg: Any) -> None:
    for user in USERS:
        if pg.query("SELECT 1 AS one FROM pg_roles WHERE rolname = :u", {"u": user}):
            pg.execute('DROP OWNED BY "' + user + '"')
            pg.execute('DROP ROLE "' + user + '"')


@pytest.fixture
def fresh(pg: Any) -> Iterator[Any]:
    migrate = pytest.importorskip("rqa_cdk.ddl.migrate")
    migrations = migrate.load_migrations(MIGRATIONS)

    def reset() -> None:
        migrate.rollback(pg, migrations)
        _drop_users(pg)
        migrate.ensure_users(pg, {u: "Fake" + u.replace("_", "") + "Pass1234" for u in USERS})
        migrate.apply(pg, migrations)

    reset()
    yield reset
    migrate.rollback(pg, migrations)
    _drop_users(pg)
    pg.execute("GRANT USAGE ON SCHEMA public TO PUBLIC")


@pytest.mark.pg
def test_aurora_rows_keep_their_types(pg: Any, fresh: Any, tmp_path: Path) -> None:
    pg.execute(
        "INSERT INTO meta.clause (clause_ver_id, clause_key, doc_id, version_id, text, text_sha,"
        " valid_from, doc_status, file_sha, parsed_prefix, source, version_basis, published_at,"
        " window_state, section_path, run_id) VALUES ('a1@2026-01-01', 'a1', 'doc-a',"
        " '2026-01-01', '본문 ''따옴표''', 's', 20260101, 'final', 'f', 'parsed/x/', 'LAW',"
        " 'effective', DATE '2025-12-01', 'open', ARRAY['장', '제1조'], 'ingest-2026-12-07')"
    )
    pg.execute(
        "INSERT INTO kg.node (id, label, props, run_id) VALUES"
        " ('n1', 'Clause', '{\"a\": [1, 2], \"b\": null}', 'ingest-2026-12-07')"
    )
    snapshot = "SELECT to_jsonb(t)::text AS row FROM %s t"
    before = {t: pg.query(snapshot % t) for t in ("meta.clause", "kg.node")}
    src = B.Sources(FakeObjectStore(), FakeTable(), pg)
    root = tmp_path / EXPORT_ID
    manifest = B.export_all(src, root, EXPORT_ID, {})
    assert manifest["counts"]["aurora"]["meta.clause"] == 1

    fresh()  # empty schema again, as after a new deploy
    assert B.count_rows(pg, "meta.clause") == 0
    result = B.restore_all(B.Sources(FakeObjectStore(), FakeTable(), pg), root)
    assert B.differences(result) == []
    after = {t: pg.query(snapshot % t) for t in ("meta.clause", "kg.node")}
    assert after == before
    (row,) = pg.query("SELECT section_path, published_at FROM meta.clause")
    assert row["section_path"] == ["장", "제1조"]
    assert str(row["published_at"]) == "2025-12-01"
    # a second restore keeps the rows (ON CONFLICT DO NOTHING) and the counts stay equal
    assert B.differences(B.restore_all(B.Sources(FakeObjectStore(), FakeTable(), pg), root)) == []

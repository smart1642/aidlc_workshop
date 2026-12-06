"""rqa_cdk.ddl.migrate without a database (fake Data API). The pg job runs the real thing."""

from __future__ import annotations

from pathlib import Path

import pytest
from cdk_fakes import CLUSTER, MASTER, FakeRdsData

from rqa_cdk.ddl import migrate
from rqa_cdk.ddl.handler import migrations_dir
from rqa_common.aurora import DataApi
from rqa_common.errors import InvalidError

REPO_MIGRATIONS = Path(__file__).resolve().parents[3] / "db" / "migrations"


def _db(fake: FakeRdsData) -> DataApi:
    return DataApi(CLUSTER, MASTER, "rqa", client=fake, sleep=lambda _s: None)


def _write(folder: Path, files: dict[str, str]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")
    return folder


PAIR = {
    "20261206_0001_a.sql": "CREATE SCHEMA a; -- first\nCREATE TABLE a.t (\n  x int\n);\n",
    "20261206_0001_a_rollback.sql": "DROP SCHEMA a CASCADE;\n",
    "20261206_0002_b.sql": "CREATE TABLE a.u (y text DEFAULT 'a;b');\n",
    "20261206_0002_b_rollback.sql": "DROP TABLE a.u;\n",
}


def test_split_statements_handles_comments_and_multiline() -> None:
    sql = "-- head\nCREATE TABLE t (\n  a text DEFAULT '--x' -- note\n);\n\nSELECT 1;  -- tail\n"
    assert migrate.split_statements(sql) == [
        "CREATE TABLE t (\n  a text DEFAULT '--x'\n)",
        "SELECT 1",
    ]


@pytest.mark.parametrize(
    ("sql", "message"),
    [
        ("DO $$ BEGIN END $$;\n", "dollar-quoted"),
        ("SELECT 1;\nSELECT 2\n", "does not end"),
    ],
)
def test_split_statements_rejects(sql: str, message: str) -> None:
    with pytest.raises(migrate.MigrationError, match=message):
        migrate.split_statements(sql)


def test_dollar_sign_in_comment_is_fine() -> None:
    assert migrate.split_statements("-- no DO $$ blocks\nSELECT 1;\n") == ["SELECT 1"]


def test_load_repo_migrations() -> None:
    migrations = migrate.load_migrations(REPO_MIGRATIONS)
    versions = [m.version for m in migrations]
    assert versions[:7] == [1, 2, 3, 4, 5, 6, 9]
    assert 40 in versions  # Q08 meta.clause_change.from_key (D-128)
    assert 50 in versions  # Q11 meta.clause.codes
    assert versions == sorted(set(versions))
    assert migrations[0].name == "schemas"
    assert all(m.statements and m.rollback_statements for m in migrations)
    assert migrations_dir() == REPO_MIGRATIONS


@pytest.mark.parametrize(
    ("files", "message"),
    [
        ({"0001_a.sql": "SELECT 1;\n"}, "bad migration file name"),
        ({"20261206_0001_a.sql": "SELECT 1;\n"}, "missing _rollback"),
        ({"20261206_0001_a_rollback.sql": "SELECT 1;\n"}, "without a migration"),
        (
            {
                **PAIR,
                "20261207_0002_c.sql": "SELECT 1;\n",
                "20261207_0002_c_rollback.sql": "SELECT 1;\n",
            },
            "used twice",
        ),
        (
            {"20261206_0001_a.sql": "SELECT 1\n", "20261206_0001_a_rollback.sql": "SELECT 1;\n"},
            "end with",
        ),
    ],
)
def test_load_rejects_bad_folders(tmp_path: Path, files: dict[str, str], message: str) -> None:
    with pytest.raises(migrate.MigrationError, match=message):
        migrate.load_migrations(_write(tmp_path, files))


def test_folder_hash_changes_with_content(tmp_path: Path) -> None:
    folder = _write(tmp_path, PAIR)
    first = migrate.folder_hash(folder)
    assert first == migrate.folder_hash(folder)
    (folder / "20261206_0002_b.sql").write_text("CREATE TABLE a.u (y int);\n", encoding="utf-8")
    assert migrate.folder_hash(folder) != first


def test_apply_skip_and_rollback(tmp_path: Path) -> None:
    migrations = migrate.load_migrations(_write(tmp_path, PAIR))
    fake = FakeRdsData()
    db = _db(fake)
    assert migrate.rollback(db, migrations).rolled_back == []  # no ledger yet
    first = migrate.apply(db, migrations)
    assert (first.applied, first.skipped) == ([1, 2], [])
    assert fake.executed[2:] == [
        "CREATE SCHEMA a",
        "CREATE TABLE a.t (\n  x int\n)",
        "CREATE TABLE a.u (y text DEFAULT 'a;b')",
    ]
    again = migrate.apply(db, migrations)
    assert (again.applied, again.skipped) == ([], [1, 2])
    assert migrate.rollback(db, migrations, to_version=1).rolled_back == [2]
    assert sorted(fake.ledger) == [1]
    assert migrate.rollback(db, migrations).rolled_back == [1]
    assert fake.ledger == {}


def test_apply_refuses_edited_or_unknown_versions(tmp_path: Path) -> None:
    migrations = migrate.load_migrations(_write(tmp_path, PAIR))
    fake = FakeRdsData()
    migrate.apply(_db(fake), migrations)
    fake.ledger[1]["checksum"] = "0" * 64
    with pytest.raises(migrate.MigrationError, match="checksum differs"):
        migrate.apply(_db(fake), migrations)
    fake.ledger[1]["checksum"] = migrations[0].checksum
    fake.ledger[7] = {"version": 7, "name": "gone", "checksum": "x"}
    with pytest.raises(migrate.MigrationError, match="no file: 7"):
        migrate.apply(_db(fake), migrations)
    with pytest.raises(migrate.MigrationError, match="no file for applied version 7"):
        migrate.rollback(_db(fake), migrations)


def test_failed_file_leaves_no_ledger_row(tmp_path: Path) -> None:
    migrations = migrate.load_migrations(_write(tmp_path, PAIR))
    fake = FakeRdsData(fail_on="a.u")
    with pytest.raises(InvalidError, match="BadRequestException"):
        migrate.apply(_db(fake), migrations)
    assert sorted(fake.ledger) == [1]
    assert fake.rollbacks == 1


def test_ensure_users_creates_then_alters() -> None:
    fake = FakeRdsData(roles=("rqa_etl",))
    done = migrate.ensure_users(_db(fake), {"rqa_kb": "A" * 16, "rqa_etl": "b1" * 10})
    assert done == ["rqa_etl", "rqa_kb"]
    assert fake.executed == [
        'ALTER ROLE "rqa_etl" WITH LOGIN PASSWORD \'' + "b1" * 10 + "'",
        'CREATE ROLE "rqa_kb" WITH LOGIN PASSWORD \'' + "A" * 16 + "'",
    ]


@pytest.mark.parametrize(
    ("user", "password", "message"),
    [
        ("postgres", "A" * 16, "bad DB user name"),
        ('rqa_x"; DROP', "A" * 16, "bad DB user name"),
        ("rqa_kb", "short1", "outside"),
        ("rqa_kb", "A" * 15 + "'", "outside"),
    ],
)
def test_ensure_users_rejects(user: str, password: str, message: str) -> None:
    fake = FakeRdsData()
    with pytest.raises(migrate.MigrationError, match=message) as info:
        migrate.ensure_users(_db(fake), {user: password})
    assert password not in str(info.value)
    assert fake.executed == []

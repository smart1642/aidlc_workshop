"""db/migrations on a real PostgreSQL + pgvector (CI job pg / local): apply -> rollback -> apply.

Needs RQA_TEST_PG_DSN pointing at a local database with a superuser (CI: the pgvector service
container). The test creates the 5 DB users with fake passwords and removes everything it made.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

# rqa_cdk is not in the Python 3.9 venv of make test-py39 (it only collects tests/unit).
migrate = pytest.importorskip("rqa_cdk.ddl.migrate")

pytestmark = pytest.mark.pg

MIGRATIONS = Path(__file__).resolve().parents[3] / "db" / "migrations"
USERS = ("rqa_app", "rqa_etl", "rqa_kb", "rqa_logwriter", "rqa_readonly")
SCHEMAS = ("meta", "kg", "review", "app", "bedrock_integration", "rqa_test")


def _schemas(pg: Any) -> set[str]:
    rows = pg.query(
        "SELECT nspname FROM pg_namespace WHERE nspname = ANY(:n::text[])", {"n": list(SCHEMAS)}
    )
    return {r["nspname"] for r in rows}


def _priv(pg: Any, user: str, table: str, privilege: str) -> bool:
    rows = pg.query(
        "SELECT has_table_privilege(:u, :t, :p) AS ok", {"u": user, "t": table, "p": privilege}
    )
    return bool(rows[0]["ok"])


def _drop_users(pg: Any) -> None:
    for user in USERS:
        if pg.query("SELECT 1 AS one FROM pg_roles WHERE rolname = :u", {"u": user}):
            pg.execute('DROP OWNED BY "' + user + '"')
            pg.execute('DROP ROLE "' + user + '"')


@pytest.fixture
def clean(pg: Any) -> Iterator[Any]:
    migrations = migrate.load_migrations(MIGRATIONS)
    migrate.rollback(pg, migrations)
    _drop_users(pg)
    yield pg
    migrate.rollback(pg, migrations)
    _drop_users(pg)
    pg.execute("GRANT USAGE ON SCHEMA public TO PUBLIC")


def test_apply_rollback_reapply(clean: Any) -> None:
    pg = clean
    migrations = migrate.load_migrations(MIGRATIONS)
    versions = [m.version for m in migrations]
    assert migrate.ensure_users(
        pg, {u: "Fake" + u.replace("_", "") + "Pass1234" for u in USERS}
    ) == list(USERS)
    assert migrate.apply(pg, migrations).applied == versions
    assert _schemas(pg) == set(SCHEMAS)
    assert pg.query("SELECT extname FROM pg_extension WHERE extname = 'vector'") == [
        {"extname": "vector"}
    ]
    assert migrate.apply(pg, migrations).skipped == versions

    assert _priv(pg, "rqa_etl", "meta.clause", "INSERT")
    assert not _priv(pg, "rqa_etl", "meta.clause", "DELETE")
    assert _priv(pg, "rqa_app", "meta.clause", "SELECT")
    assert not _priv(pg, "rqa_app", "meta.clause", "INSERT")
    assert _priv(pg, "rqa_app", "review.decision", "INSERT")
    assert _priv(pg, "rqa_logwriter", "app.query_log", "INSERT")
    assert not _priv(pg, "rqa_logwriter", "app.query_log", "SELECT")
    assert not _priv(pg, "rqa_readonly", "kg.node", "UPDATE")
    assert _priv(pg, "rqa_kb", "bedrock_integration.bedrock_kb", "DELETE")
    assert not _priv(pg, "rqa_etl", "bedrock_integration.bedrock_kb", "SELECT")
    # Q11 (0050): meta.clause.codes text[] + GIN
    assert pg.query("SELECT to_regclass('meta.clause_codes_gin') IS NOT NULL AS ok") == [
        {"ok": True}
    ]
    # Q12 (0060): the review node inserts review.item as rqa_logwriter, nothing more (D-053)
    assert _priv(pg, "rqa_logwriter", "review.item", "INSERT")
    assert not _priv(pg, "rqa_logwriter", "review.item", "SELECT")
    assert not _priv(pg, "rqa_logwriter", "review.item", "UPDATE")
    assert not _priv(pg, "rqa_logwriter", "review.decision", "INSERT")
    # Q19 (0170): rqa_app reads and adds pattern decisions, never changes them (D-090)
    assert _priv(pg, "rqa_app", "app.pattern_decision", "SELECT")
    assert _priv(pg, "rqa_app", "app.pattern_decision", "INSERT")
    assert not _priv(pg, "rqa_app", "app.pattern_decision", "UPDATE")
    assert not _priv(pg, "rqa_app", "app.pattern_decision", "DELETE")

    assert migrate.rollback(pg, migrations).rolled_back == versions[::-1]
    assert _schemas(pg) == set()
    assert migrate.apply(pg, migrations).applied == versions
    ledger = pg.query("SELECT version, checksum FROM meta.schema_migration ORDER BY version")
    assert ledger == [{"version": m.version, "checksum": m.checksum} for m in migrations]


def test_ensure_users_twice_updates_password(clean: Any) -> None:
    pg = clean
    migrate.ensure_users(pg, {"rqa_kb": "A" * 20})
    migrate.ensure_users(pg, {"rqa_kb": "B" * 20})
    rows = pg.query("SELECT rolcanlogin FROM pg_roles WHERE rolname = 'rqa_kb'")
    assert rows == [{"rolcanlogin": True}]


def test_rollback_to_version_keeps_lower(clean: Any) -> None:
    pg = clean
    migrations = migrate.load_migrations(MIGRATIONS)
    migrate.ensure_users(pg, {u: "Fake" + u.replace("_", "") + "Pass1234" for u in USERS})
    migrate.apply(pg, migrations)
    higher = [m.version for m in migrations if m.version > 5]
    assert migrate.rollback(pg, migrations, to_version=5).rolled_back == higher[::-1]
    assert _schemas(pg) == set(SCHEMAS)
    assert pg.query("SELECT to_regclass('bedrock_integration.bedrock_kb') AS t") == [{"t": None}]
    assert migrate.apply(pg, migrations).applied == higher

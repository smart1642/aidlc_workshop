"""Fixtures of the glue tests (Python 3.9 syntax)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from tests.unit.helpers import REPO_ROOT

MIGRATIONS = REPO_ROOT / "db" / "migrations"
USERS = ("rqa_app", "rqa_etl", "rqa_kb", "rqa_logwriter", "rqa_readonly")


def _drop_users(pg: Any) -> None:
    for user in USERS:
        if pg.query("SELECT 1 AS one FROM pg_roles WHERE rolname = :u", {"u": user}):
            pg.execute('DROP OWNED BY "' + user + '"')
            pg.execute('DROP ROLE "' + user + '"')


@pytest.fixture
def db(pg: Any) -> Iterator[Any]:
    """A fresh schema from db/migrations; statements run as `rqa_etl` (SET ROLE), so the
    grants of 0009 are tested together with the SQL."""
    # rqa_cdk is not in the Python 3.9 venv of make test-py39
    migrate = pytest.importorskip("rqa_cdk.ddl.migrate")
    migrations = migrate.load_migrations(MIGRATIONS)
    migrate.rollback(pg, migrations)
    _drop_users(pg)
    migrate.ensure_users(pg, {u: "Fake" + u.replace("_", "") + "Pass1234" for u in USERS})
    migrate.apply(pg, migrations)
    pg.execute("SET ROLE rqa_etl")
    yield pg
    pg.execute("RESET ROLE")
    migrate.rollback(pg, migrations)
    _drop_users(pg)
    pg.execute("GRANT USAGE ON SCHEMA public TO PUBLIC")

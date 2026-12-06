"""Shared fixtures for tests/unit (Python 3.9 syntax: also loaded by make test-py39)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import pytest

from tests.unit.helpers import EXAMPLES, REPO_ROOT, load_json

# The agent tests need the `agent` group (strands, bedrock-agentcore); the Python 3.9 venv of
# `make test-py39` has only the rqa_common wheel, so it does not collect them.
collect_ignore = [] if importlib.util.find_spec("strands") else ["agent"]


@pytest.fixture
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture
def ids_vectors() -> Any:
    return load_json(EXAMPLES / "ids.json")


@pytest.fixture(autouse=True)
def _clean_config_cache() -> Any:
    from rqa_common import config

    config.clear_cache()
    yield
    config.clear_cache()


LOCAL_PG_HOSTS = ("localhost", "127.0.0.1", "::1", "")


@pytest.fixture
def pg() -> Any:
    """PgSql on RQA_TEST_PG_DSN (pg tests). Skips without it; refuses a non-local host."""
    import os

    dsn = os.environ.get("RQA_TEST_PG_DSN", "")
    if not dsn:
        pytest.skip("RQA_TEST_PG_DSN is not set (CI job pg or a local PostgreSQL)")
    from psycopg.conninfo import conninfo_to_dict

    host = str(conninfo_to_dict(dsn).get("host") or "")
    if host not in LOCAL_PG_HOSTS and not host.startswith("/"):
        pytest.fail("pg tests run on a local database only, not " + host)
    from rqa_common.adapters.pg_local import PgSql

    db = PgSql(dsn)
    yield db
    db.close()

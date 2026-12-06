"""`Sql` port on a direct PostgreSQL connection (03-architecture.md 5, D-050).

Used by the `pg` tests (local PostgreSQL or the CI service container) and nowhere in AWS. It takes
the same SQL as `rqa_common.aurora.DataApi`: `:name` parameters, `:name::text[]` casts, one
statement per call. The DSN comes from RQA_TEST_PG_DSN (`PgSql.from_env()`).

Differences from the Data API that callers must not depend on: rows come back with native Python
types (datetime, Decimal, dict) instead of the Data API JSON strings.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any, Optional

from rqa_common.config import settings
from rqa_common.errors import InvalidError, UnavailableError

_NAME_START = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_"
_NAME_CHARS = _NAME_START + "0123456789"


def to_pyformat(sql: str) -> tuple[str, list[str]]:
    """`:name` -> `%(name)s` for psycopg. `::casts`, quoted text, identifiers and comments stay.

    Literal `%` is doubled. Returns the new SQL and the parameter names in order of appearance.
    """
    out: list[str] = []
    names: list[str] = []
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch in ("'", '"'):
            end = i + 1
            while end < n:
                if sql[end] == ch:
                    if end + 1 < n and sql[end + 1] == ch:  # doubled quote inside the literal
                        end += 2
                        continue
                    break
                end += 1
            if end >= n:
                raise InvalidError("unterminated quote in SQL")
            out.append(sql[i : end + 1].replace("%", "%%"))
            i = end + 1
        elif ch == "-" and sql.startswith("--", i):
            end = sql.find("\n", i)
            end = n if end < 0 else end
            out.append(sql[i:end].replace("%", "%%"))
            i = end
        elif ch == ":" and sql.startswith("::", i):
            out.append("::")
            i += 2
        elif ch == ":" and i + 1 < n and sql[i + 1] in _NAME_START:
            end = i + 1
            while end < n and sql[end] in _NAME_CHARS:
                end += 1
            name = sql[i + 1 : end]
            names.append(name)
            out.append("%(" + name + ")s")
            i = end
        elif ch == "%":
            out.append("%%")
            i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out), names


def _adapt(params: Optional[Mapping[str, Any]], names: Sequence[str]) -> dict[str, Any]:
    from psycopg.types.json import Jsonb

    given = dict(params or {})
    missing = sorted(set(names) - set(given))
    if missing:
        raise InvalidError("missing SQL parameters: " + ", ".join(missing))
    out: dict[str, Any] = {}
    for key, value in given.items():
        if isinstance(value, dict):
            out[key] = Jsonb(value)
        elif isinstance(value, tuple):
            out[key] = list(value)
        else:
            out[key] = value
    return out


class PgSql:
    """`Sql` port (query · execute · batch) + `transaction()` on one psycopg connection."""

    def __init__(self, dsn: str, *, connect_timeout_s: int = 10) -> None:
        if not dsn:
            raise InvalidError("dsn is required")
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as e:  # pragma: no cover - depends on the installed extra
            raise UnavailableError("psycopg is not installed", hint="install rqa-common[pg]") from e
        try:
            self._conn = psycopg.connect(
                dsn, autocommit=True, row_factory=dict_row, connect_timeout=connect_timeout_s
            )
        except psycopg.OperationalError as e:
            raise UnavailableError("cannot connect to PostgreSQL: " + type(e).__name__) from e
        self._in_tx = False

    @classmethod
    def from_env(cls, environ: Optional[Mapping[str, str]] = None) -> PgSql:
        """Connect with RQA_TEST_PG_DSN (ConfigError when it is not set)."""
        return cls(settings(environ).test_pg_dsn)

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> PgSql:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def query(self, sql: str, params: Optional[Mapping[str, Any]] = None) -> list[dict[str, Any]]:
        text, names = to_pyformat(sql)
        with self._conn.cursor() as cur:
            cur.execute(text.encode(), _adapt(params, names))
            if cur.description is None:
                return []
            return list(cur.fetchall())

    def execute(self, sql: str, params: Optional[Mapping[str, Any]] = None) -> int:
        text, names = to_pyformat(sql)
        with self._conn.cursor() as cur:
            cur.execute(text.encode(), _adapt(params, names))
            return max(cur.rowcount, 0)

    def batch(self, sql: str, param_sets: Sequence[Mapping[str, Any]], chunk: int = 500) -> int:
        if chunk < 1:
            raise InvalidError("chunk must be at least 1")
        text, names = to_pyformat(sql)
        done = 0
        with self._conn.cursor() as cur:
            for start in range(0, len(param_sets), chunk):
                part = param_sets[start : start + chunk]
                cur.executemany(text.encode(), [_adapt(p, names) for p in part])
                done += len(part)
        return done

    @contextmanager
    def transaction(self) -> Iterator[PgSql]:
        """Commit on success, roll back and re-raise on any exception (like DataApi)."""
        if self._in_tx:
            raise InvalidError("nested transactions are not supported")
        self._in_tx = True
        try:
            with self._conn.transaction():
                yield self
        finally:
            self._in_tx = False

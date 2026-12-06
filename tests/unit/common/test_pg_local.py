"""rqa_common.adapters.pg_local: SQL rewriting (no database) and the pg-marked database tests."""

from __future__ import annotations

from typing import Any

import pytest

from rqa_common.adapters.pg_local import PgSql, _adapt, to_pyformat
from rqa_common.errors import ConfigError, InvalidError, UnavailableError


def test_to_pyformat_names_casts_quotes_comments() -> None:
    sql = "SELECT :a::text[], ':b', \"c:d\", x % 2 -- :e 5%\nFROM t WHERE y = :f_1"
    text, names = to_pyformat(sql)
    assert names == ["a", "f_1"]
    assert text == "SELECT %(a)s::text[], ':b', \"c:d\", x %% 2 -- :e 5%%\nFROM t WHERE y = %(f_1)s"


def test_to_pyformat_doubled_quote_and_percent_in_literal() -> None:
    text, names = to_pyformat("SELECT 'it''s 100%', :x")
    assert (text, names) == ("SELECT 'it''s 100%%', %(x)s", ["x"])


@pytest.mark.parametrize("sql", ["SELECT 'open", 'SELECT "open'])
def test_to_pyformat_rejects_unterminated_quote(sql: str) -> None:
    with pytest.raises(InvalidError, match="unterminated"):
        to_pyformat(sql)


def test_adapt_converts_and_checks_missing() -> None:
    out = _adapt({"j": {"k": 1}, "t": (1, 2), "s": "v"}, ["j", "t", "s"])
    assert type(out["j"]).__name__ == "Jsonb"
    assert out["t"] == [1, 2]
    assert out["s"] == "v"
    with pytest.raises(InvalidError, match="missing SQL parameters: b"):
        _adapt({"a": 1}, ["a", "b"])


def test_constructor_and_env_errors() -> None:
    with pytest.raises(InvalidError, match="dsn"):
        PgSql("")
    with pytest.raises(ConfigError):
        PgSql.from_env({})
    with pytest.raises(UnavailableError, match="cannot connect"):
        PgSql("postgresql://nobody@127.0.0.1:1/none", connect_timeout_s=1)


def _delete_then_fail(pg: Any) -> None:
    with pg.transaction() as tx:
        tx.execute("DELETE FROM pg_local_probe")
        raise RuntimeError("roll back")


@pytest.mark.pg
def test_query_execute_batch_transaction(pg: Any) -> None:
    pg.execute("DROP TABLE IF EXISTS pg_local_probe")
    pg.execute("CREATE TEMP TABLE pg_local_probe (id int PRIMARY KEY, tags text[], doc jsonb)")
    assert (
        pg.execute(
            "INSERT INTO pg_local_probe VALUES (:i, :t::text[], :d)",
            {"i": 1, "t": ("a", "b"), "d": {"k": 1}},
        )
        == 1
    )
    assert (
        pg.batch(
            "INSERT INTO pg_local_probe (id) VALUES (:i)", [{"i": n} for n in range(2, 7)], chunk=2
        )
        == 5
    )
    rows = pg.query("SELECT id, tags, doc FROM pg_local_probe WHERE id = :i", {"i": 1})
    assert rows == [{"id": 1, "tags": ["a", "b"], "doc": {"k": 1}}]
    assert pg.query("SELECT count(*) AS n FROM pg_local_probe WHERE id % 2 = 0") == [{"n": 3}]
    with pytest.raises(RuntimeError, match="roll back"):
        _delete_then_fail(pg)
    assert pg.query("SELECT count(*) AS n FROM pg_local_probe") == [{"n": 6}]
    with pg.transaction() as tx:
        with pytest.raises(InvalidError, match="nested"), tx.transaction():
            pass  # pragma: no cover
        tx.execute("DELETE FROM pg_local_probe WHERE id > :i", {"i": 3})
    assert pg.query("SELECT count(*) AS n FROM pg_local_probe") == [{"n": 3}]
    assert pg.execute("CREATE TEMP TABLE IF NOT EXISTS pg_local_probe (id int)") == 0
    with pytest.raises(InvalidError, match="chunk"):
        pg.batch("SELECT 1", [], chunk=0)

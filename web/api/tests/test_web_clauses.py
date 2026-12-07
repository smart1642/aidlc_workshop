"""`GET /api/clauses?ver=` (11-web.md 3 · 14, D-063 · D-095): the `clause{}` of get_clause,
400 for a bad `ver`, 404 for an unknown one, `?ver=` only."""

from __future__ import annotations

from urllib.parse import quote

import pytest
from web_helpers import CVID, Env

from rqa_common.errors import InvalidError
from rqa_web.services.aurora import FixtureClauseSql, check_ver, fixture_rows


def test_clause_by_ver_returns_the_clause_object() -> None:
    env = Env()
    r = env.client().get("/api/clauses?ver=" + quote(CVID, safe=""))
    assert r.status_code == 200
    clause = r.json()
    assert clause["clause_ver_id"] == CVID
    assert clause["valid_to"] == "9999-12-31"
    assert clause["text"].startswith("제조업자는")
    assert {"text_html", "section_path", "source_url", "doc_status"} <= set(clause)


@pytest.mark.parametrize("ver", ["", "nope", "MFDS/X/제1조@2024-13-01", "A" * 513])
def test_bad_ver_is_400(ver: str) -> None:
    r = Env().client().get("/api/clauses", params={"ver": ver})
    assert r.status_code == 400
    assert r.json()["error"]["detail"] == "ver"


def test_missing_ver_and_unknown_id() -> None:
    env = Env()
    assert env.client().get("/api/clauses").json()["error"]["detail"] == "ver"
    r = env.client().get("/api/clauses", params={"ver": "MFDS/MFDS-GMP-REG/제1조@2020-01-01"})
    assert (r.status_code, r.json()["error"]["code"]) == (404, "NOT_FOUND")
    assert env.anonymous().get("/api/clauses", params={"ver": CVID}).status_code == 401


def test_check_ver_and_fixture_sql_read_only() -> None:
    assert check_ver(CVID) == CVID
    with pytest.raises(InvalidError):
        check_ver(None)
    sql = FixtureClauseSql()
    assert CVID in fixture_rows()
    assert sql.query("SELECT", {"cvid": "x"}) == []
    assert sql.query("SELECT") == []
    with pytest.raises(InvalidError):
        sql.execute("DELETE")
    with pytest.raises(InvalidError):
        sql.batch("INSERT", [{}])

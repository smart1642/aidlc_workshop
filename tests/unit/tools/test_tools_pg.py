"""Tool SQL on PostgreSQL (marker pg): revision_chain (08-graph.md 6 test list), get_clause and
the meta.clause re-check of search_clauses. Rows are written as rqa_etl, read as rqa_readonly."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date
from typing import Any

import pytest

from rqa_common.adapters.fake import FakeVectorSearch
from tests.unit.glue.conftest import db as db
from tests.unit.tools.rows import KEY, clause_row, hit
from tools.common import ToolDeps
from tools.graph.impl import revision_chain
from tools.search.impl import get_clause, search_clauses

pytestmark = pytest.mark.pg
TODAY = date(2026, 12, 6)

CLAUSE_SQL = """INSERT INTO meta.clause (clause_ver_id, clause_key, doc_id, version_id, text,
  text_sha, valid_from, valid_to, doc_status, file_sha, parsed_prefix, source, version_basis,
  window_state, section_path, number, run_id)
VALUES (:clause_ver_id, :clause_key, :doc_id, :version_id, :text, :text_sha, :valid_from,
  :valid_to, :doc_status, :file_sha, 'parsed/x/', :source, :version_basis, :window_state,
  :section_path::text[], :number, 'run-test')"""


def _clause(
    db: Any,
    row: dict[str, Any],
) -> None:
    params = {
        k: row[k]
        for k in (
            "clause_ver_id",
            "clause_key",
            "doc_id",
            "version_id",
            "text",
            "text_sha",
            "valid_from",
            "valid_to",
            "doc_status",
            "file_sha",
            "source",
            "version_basis",
            "window_state",
            "number",
        )
    }
    params["section_path"] = json.loads(row["section_path"])
    db.execute(CLAUSE_SQL, params)
    db.execute(
        """INSERT INTO kg.node (id, label, props, valid_from, valid_to, doc_status, run_id)
VALUES (:id, 'Clause', :props, :vf, :vt, :st, 'run-test')""",
        {
            "id": "Clause:" + row["clause_ver_id"],
            "props": {
                "clause_ver_id": row["clause_ver_id"],
                "version_id": row["version_id"],
                "text_sha": row["text_sha"],
                "window_state": row["window_state"],
            },
            "vf": row["valid_from"],
            "vt": row["valid_to"],
            "st": row["doc_status"],
        },
    )


def _edge(
    db: Any,
    new: str,
    old: str,
    *,
    same: bool = False,
    draft: bool = False,
    in_source: bool = True,
) -> None:
    db.execute(
        """INSERT INTO kg.edge
  (id, label, src, dst, props, how, confidence, draft, in_source, run_id)
VALUES (:id, 'SUPERSEDES', :src, :dst, :props, 'rule', 0.9, :draft, :ins, 'run-test')""",
        {
            "id": "SUPERSEDES:" + new + ">" + old,
            "src": "Clause:" + KEY + "@" + new,
            "dst": "Clause:" + KEY + "@" + old,
            "props": {"same_text": same, "skipped": 0},
            "draft": draft,
            "ins": in_source,
        },
    )


@pytest.fixture
def chain_db(db: Any) -> Iterator[Any]:
    _clause(
        db, clause_row("2019-01-01", valid_from=20190101, valid_to=20210301, window_state="closed")
    )
    _clause(
        db, clause_row("2021-03-01", valid_from=20210301, valid_to=20240801, window_state="closed")
    )
    _clause(db, clause_row("2024-08-01"))
    _edge(db, "2021-03-01", "2019-01-01", same=True)
    _edge(db, "2024-08-01", "2021-03-01")
    db.execute("RESET ROLE")
    db.execute("SET ROLE rqa_readonly")
    yield db
    db.execute("RESET ROLE")
    db.execute("SET ROLE rqa_etl")


def _deps(db: Any, kb: Any = None) -> ToolDeps:
    return ToolDeps(sql=db, kb=kb, today=lambda: TODAY)


def test_three_version_chain_oldest_first(chain_db: Any) -> None:
    out = revision_chain(_deps(chain_db), {"clause_key": KEY})
    assert [s["version_id"] for s in out["steps"]] == ["2019-01-01", "2021-03-01", "2024-08-01"]
    assert [s["change_type"] for s in out["steps"]] == ["first", "unchanged", "modified"]
    assert out["steps"][-1]["is_current"] is True
    # as_of in the middle starts at the version valid on that day
    mid = revision_chain(_deps(chain_db), {"clause_key": KEY, "as_of": "2022-01-01"})
    assert [s["version_id"] for s in mid["steps"]] == ["2019-01-01", "2021-03-01"]
    none = revision_chain(_deps(chain_db), {"clause_key": "MFDS/NONE/1"})
    assert none["not_confirmed"] is True


def test_draft_and_closed_edges_stop_the_chain(db: Any) -> None:
    _clause(
        db, clause_row("2021-03-01", valid_from=20210301, valid_to=20240801, window_state="closed")
    )
    _clause(db, clause_row("2024-08-01"))
    _clause(
        db, clause_row("2019-01-01", valid_from=20190101, valid_to=20210301, window_state="closed")
    )
    _edge(db, "2024-08-01", "2021-03-01", draft=True)
    _edge(db, "2021-03-01", "2019-01-01", in_source=False)
    _edge(db, "2019-01-01", "2024-08-01")  # a cycle must still end
    out = revision_chain(_deps(db), {"clause_key": KEY})
    assert [s["version_id"] for s in out["steps"]] == ["2024-08-01"]
    old = revision_chain(_deps(db), {"clause_key": KEY, "as_of": "2020-01-01"})
    assert [s["version_id"] for s in old["steps"]] == ["2024-08-01", "2019-01-01"]


def test_get_clause_and_search_recheck_on_postgres(chain_db: Any) -> None:
    now = get_clause(_deps(chain_db), {"clause_key": KEY})
    assert now["clause"]["version_id"] == "2024-08-01"
    assert now["clause"]["section_path"] == ["제3장", "제12조의2"]
    old = get_clause(_deps(chain_db), {"clause_ver_id": KEY + "@2019-01-01"})
    assert old["clause"]["valid_to"] == "2021-03-01"
    gap = get_clause(_deps(chain_db), {"clause_key": KEY, "as_of": "2018-01-01"})
    assert (gap["found"], gap["nearest_prior"]) == (False, None)
    kb = FakeVectorSearch().script(
        None, [hit(KEY + "@2019-01-01", 0.9), hit(KEY + "@2024-08-01", 0.8)]
    )
    out = search_clauses(_deps(chain_db, kb), {"query": "제12조의2 보고", "doc_id": "MFDS-GMP-REG"})
    # the 2019 version is not valid today: meta.clause drops it; the code channel finds today's
    assert [i["clause_ver_id"] for i in out["items"]] == [KEY + "@2024-08-01"]
    assert out["items"][0]["score"] == 1.0
    past = search_clauses(_deps(chain_db, kb), {"query": "보고", "as_of": "2020-06-01"})
    assert [i["clause_ver_id"] for i in past["items"]] == [KEY + "@2019-01-01"]


def test_code_channel_finds_a_clause_through_codes_on_postgres(db: Any) -> None:
    """Q11 (0050): `211.100` finds `211.100(a)` only through meta.clause.codes (GIN)."""
    from rqa_common.codes import clause_codes

    key = "FDA/FDA-21CFR211/211.100(a)"
    row = clause_row(
        "2024-08-01", key=key, doc_id="FDA-21CFR211", source="FDA", number="211.100(a)"
    )
    _clause(db, row)
    filled = clause_row(
        "2024-08-01", key=key[:-3] + "(b)", doc_id="FDA-21CFR211", source="FDA", number="211.100(b)"
    )
    _clause(db, filled)
    db.execute(
        "UPDATE meta.clause SET codes = :codes::text[] WHERE clause_ver_id = :id",
        {"codes": clause_codes("211.100(a)"), "id": row["clause_ver_id"]},
    )
    db.execute("RESET ROLE")
    db.execute("SET ROLE rqa_readonly")
    try:
        kb = FakeVectorSearch().script(None, [])
        out = search_clauses(
            _deps(db, kb), {"query": "§ 211.100 batch review", "doc_id": "FDA-21CFR211"}
        )
    finally:
        db.execute("RESET ROLE")
        db.execute("SET ROLE rqa_etl")
    # the row without codes (211.100(b)) is not found: `number LIKE '211.100.%'` misses `(b)`
    assert [i["clause_ver_id"] for i in out["items"]] == [row["clause_ver_id"]]
    assert out["items"][0]["match"] == "code"

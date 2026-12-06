"""db/migrations files: pairs, numbers (D-095) and the received DDL (inputs 03 3 · 4)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
MIGRATIONS = ROOT / "db" / "migrations"
RECEIVED = ROOT / "inputs" / "design" / "03_data_model.md"
NAME_RE = re.compile(r"^(\d{8})_(\d{4})_([a-z0-9_]+?)(_rollback)?\.sql$")
TABLE_RE = re.compile(r"CREATE TABLE (?:IF NOT EXISTS )?([a-z_]+\.[a-z_]+) \((.*?)\n\);", re.S)
NOT_COLUMNS = ("PRIMARY", "UNIQUE", "CHECK", "CONSTRAINT", "FOREIGN", "EXCLUDE")
SCHEMAS = ("meta", "kg", "review", "app", "bedrock_integration")
USERS = ("rqa_kb", "rqa_etl", "rqa_app", "rqa_logwriter", "rqa_readonly")
# Tables added by later cards outside the received DDL (11-web.md 9.1, D-090 · D-172).
ADDED_TABLES = {
    "app.pattern_decision": [
        "site_code",
        "rule_hash",
        "decision",
        "memo",
        "pr_url",
        "user_sub",
        "ts",
    ]
}


def _sql_files() -> list[Path]:
    return sorted(MIGRATIONS.glob("*.sql"))


def _strip_comments(text: str) -> str:
    return "\n".join(line.split("--", 1)[0].rstrip() for line in text.splitlines())


def _columns(body: str) -> list[str]:
    cols, depth = [], 0
    for line in _strip_comments(body).splitlines():
        stripped = line.strip()
        if stripped and depth == 0 and not stripped.startswith(NOT_COLUMNS):
            cols.append(stripped.split()[0])
        depth += line.count("(") - line.count(")")
    return cols


def _tables(text: str) -> dict[str, list[str]]:
    return {name: _columns(body) for name, body in TABLE_RE.findall(_strip_comments(text))}


def _received_tables() -> dict[str, list[str]]:
    blocks = re.findall(r"```sql\n(.*?)```", RECEIVED.read_text(encoding="utf-8"), re.S)
    out: dict[str, list[str]] = {}
    for block in blocks:
        out.update(_tables(block))
    return out


def _migration_tables() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for path in _sql_files():
        if not path.name.endswith("_rollback.sql"):
            out.update(_tables(path.read_text(encoding="utf-8")))
    return out


def test_every_file_is_named_and_paired() -> None:
    files = _sql_files()
    assert files, "db/migrations is empty"
    forward = set()
    rollback = set()
    for path in files:
        match = NAME_RE.match(path.name)
        assert match, path.name
        stem = path.name.removesuffix("_rollback.sql").removesuffix(".sql")
        (rollback if match.group(4) else forward).add(stem)
    assert forward == rollback
    numbers = [int(NAME_RE.match(s + ".sql").group(2)) for s in sorted(forward)]  # type: ignore[union-attr]
    assert len(numbers) == len(set(numbers))
    # 0007 · 0008 left for P04 (04-data-model.md 4.1); 2nd-phase cards add theirs after 0009
    assert [n for n in numbers if n < 10] == [1, 2, 3, 4, 5, 6, 9]
    assert 40 in numbers  # Q08 meta.clause_change.from_key (D-128)
    assert 50 in numbers  # Q11 meta.clause.codes
    assert 170 in numbers  # Q19 app.pattern_decision


def test_column_parser_reads_a_table() -> None:
    sql = "CREATE TABLE a.t (\n  x int NOT NULL, -- c\n  y numeric(5,\n 2),\n  PRIMARY KEY (x)\n);"
    assert _tables(sql) == {"a.t": ["x", "y"]}


def test_tables_and_columns_match_received_ddl() -> None:
    received = _received_tables()
    ours = _migration_tables()
    assert received, "no CREATE TABLE found in inputs 03"
    assert sorted(ours) == sorted([*received, *ADDED_TABLES])
    for table, columns in {**received, **ADDED_TABLES}.items():
        assert ours[table] == columns, table


def test_first_migration_creates_extension_and_schemas() -> None:
    text = (MIGRATIONS / "20261206_0001_schemas.sql").read_text(encoding="utf-8")
    assert "CREATE EXTENSION IF NOT EXISTS vector" in text
    for schema in SCHEMAS:
        assert "CREATE SCHEMA IF NOT EXISTS " + schema in text


@pytest.mark.parametrize("path", _sql_files(), ids=lambda p: p.name)
def test_no_dollar_blocks_and_statements_end(path: Path) -> None:
    code = _strip_comments(path.read_text(encoding="utf-8")).strip()
    assert "$$" not in code
    assert code.endswith(";")


def test_grants_follow_received_rules() -> None:
    text = _strip_comments((MIGRATIONS / "20261206_0009_grants.sql").read_text(encoding="utf-8"))
    assert "REVOKE ALL ON SCHEMA public FROM PUBLIC" in text
    for user in USERS:
        assert user in text, user
    # nobody but the KB user writes the vector table; the read-only user never writes
    for line in text.splitlines():
        if "bedrock_integration" in line and line.startswith("GRANT") and "SELECT" not in line:
            assert "rqa_kb" in line, line
        if "rqa_readonly" in line and line.startswith("GRANT"):
            assert not re.search(r"INSERT|UPDATE|DELETE|ALL PRIVILEGES|CREATE", line), line
        if "rqa_etl" in line and line.startswith("GRANT"):
            assert "DELETE" not in line, line  # received 03 4: etl appends, never deletes


def test_q11_codes_migration_is_additive() -> None:
    forward = _strip_comments((MIGRATIONS / "20261206_0050_clause_codes.sql").read_text("utf-8"))
    back = _strip_comments(
        (MIGRATIONS / "20261206_0050_clause_codes_rollback.sql").read_text("utf-8")
    )
    assert "ALTER TABLE meta.clause ADD COLUMN IF NOT EXISTS codes text[];" in forward
    assert "USING gin (codes)" in forward
    assert "NOT NULL" not in forward
    assert "DROP COLUMN IF EXISTS codes" in back


def test_q12_logwriter_review_grant_is_one_insert() -> None:
    forward = _strip_comments(
        (MIGRATIONS / "20261206_0060_logwriter_review.sql").read_text("utf-8")
    )
    back = _strip_comments(
        (MIGRATIONS / "20261206_0060_logwriter_review_rollback.sql").read_text("utf-8")
    )
    grants = [line for line in forward.splitlines() if line.startswith("GRANT")]
    assert grants == [
        "GRANT USAGE ON SCHEMA review TO rqa_logwriter;",
        "GRANT INSERT ON review.item TO rqa_logwriter;",
    ]
    assert "REVOKE INSERT ON review.item FROM rqa_logwriter;" in back
    assert "REVOKE USAGE ON SCHEMA review FROM rqa_logwriter;" in back


def test_q18_daily_count_index_is_additive() -> None:
    forward = _strip_comments(
        (MIGRATIONS / "20261206_0120_query_log_user_day.sql").read_text("utf-8")
    )
    back = _strip_comments(
        (MIGRATIONS / "20261206_0120_query_log_user_day_rollback.sql").read_text("utf-8")
    )
    statements = [s.strip() for s in forward.split(";") if s.strip()]
    assert statements == [
        "CREATE INDEX IF NOT EXISTS query_log_user_ts_idx ON app.query_log (user_sub, ts DESC)"
    ]
    assert "DROP INDEX IF EXISTS app.query_log_user_ts_idx;" in back


def test_q19_pattern_decision_is_one_table_and_one_insert_grant() -> None:
    forward = _strip_comments(
        (MIGRATIONS / "20261206_0170_pattern_decision.sql").read_text("utf-8")
    )
    back = _strip_comments(
        (MIGRATIONS / "20261206_0170_pattern_decision_rollback.sql").read_text("utf-8")
    )
    grants = [line for line in forward.splitlines() if line.startswith("GRANT")]
    assert grants == ["GRANT INSERT ON app.pattern_decision TO rqa_app;"]
    assert "PRIMARY KEY (site_code, rule_hash, ts)" in forward
    assert not re.search(r"UPDATE|DELETE", forward)
    assert "DROP TABLE IF EXISTS app.pattern_decision;" in back

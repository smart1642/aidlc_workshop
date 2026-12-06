"""parser_version (07-parse-ingest-kb.md 7.1, D-039)."""

from __future__ import annotations

import re
from typing import Any

import pytest

from ingest import parse
from ingest.parse.rules import parse_rules
from ingest.parse.version import (
    lock_fingerprint,
    locked_group,
    parser_version,
    rules_hash,
)
from rqa_common.errors import InvalidError
from tests.unit.helpers import REPO_ROOT

LOCK = (REPO_ROOT / "uv.lock").read_text(encoding="utf-8")
GRAMMAR = re.compile(r"^parse-\d+\.\d+\.\d+(\+[a-z0-9]+-[0-9A-Za-z.\-]+)*\+rules-[0-9a-f]{8}$")


def test_lock_fingerprint_matches_the_current_semver() -> None:
    """Fails when the `parse` group lock or rqa_common.dates changed under the same semver:
    raise ingest.parse.VERSION and add the printed fingerprint to LOCK_FINGERPRINTS."""
    got = lock_fingerprint(LOCK)
    assert list(parse.LOCK_FINGERPRINTS)[-1] == parse.VERSION
    assert parse.LOCK_FINGERPRINTS[parse.VERSION] == got, "new parse lock fingerprint " + got


def test_lock_changes_move_the_fingerprint() -> None:
    base = lock_fingerprint(LOCK)
    bumped = LOCK.replace(
        'name = "pdfplumber"\nversion = "0.11.11"', 'name = "pdfplumber"\nversion = "0.11.12"'
    )
    assert bumped != LOCK
    assert lock_fingerprint(bumped) != base
    assert lock_fingerprint(LOCK, dates_version="other") != base
    # a package outside the group does not count
    other = LOCK.replace('name = "ruff"\nversion = "0.17.6"', 'name = "ruff"\nversion = "0.17.7"')
    assert other != LOCK
    assert lock_fingerprint(other) == base


def test_locked_group_closure_and_errors() -> None:
    group = locked_group(LOCK)
    names = {g.split("==")[0] for g in group}
    assert {"pdfplumber", "pdfminer-six", "kordoc", "jsonschema", "referencing"} <= names
    assert not names & {"pymupdf", "fitz"}  # licence gate (AGPL)
    with pytest.raises(InvalidError, match="group"):
        locked_group(LOCK, group="nope")
    with pytest.raises(InvalidError):
        locked_group("version = 1\n")


def test_parser_version_grammar_and_stability(rules: Any) -> None:
    row = {"doc_id": "X-1", "date_rules": {"approved": False}, "expected_clauses": 10}
    v1 = parser_version(rules, row)
    assert GRAMMAR.match(v1), v1
    assert v1.startswith("parse-" + parse.VERSION + "+kordoc-4.25.45+rules-")
    assert parser_version(rules, dict(row)) == v1  # same input, same version
    assert parser_version(rules, {**row, "title": "other"}) == v1  # only parse inputs count


def test_h8_moves_with_date_rules_expected_and_rules_file(rules: Any) -> None:
    row: dict[str, Any] = {"date_rules": {"approved": False}}
    h = rules_hash(rules.raw, row)
    assert rules_hash(rules.raw, {"date_rules": {"approved": False, "x": 1}}) != h
    assert rules_hash(rules.raw, {**row, "expected_clauses": 3}) != h
    assert rules_hash(rules.raw, {**row, "parse": {"method": "whole"}}) != h
    assert rules_hash(rules.raw + b"# c\n", row) != h
    crlf = parse_rules(rules.raw.replace(b"\n", b"\r\n"))
    assert rules_hash(crlf.raw, row) == h  # LF bytes

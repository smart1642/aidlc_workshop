"""Q06 MINOR additions (05-contracts.md 10.2 Q06, D-074): clauses · report · clause_rules ·
sources 1.1. New enum values are additive and readers do not fail on values they do not know."""

from __future__ import annotations

import copy
from typing import Any

import pytest

Draft202012Validator = pytest.importorskip("jsonschema").Draft202012Validator

from rqa_common import schemas  # noqa: E402
from rqa_common.enums import ClauseMethod, NumberSequence  # noqa: E402
from tests.unit.helpers import CONTRACTS, load_json  # noqa: E402


def _clauses(method: str) -> dict[str, Any]:
    doc: dict[str, Any] = copy.deepcopy(load_json(CONTRACTS / "examples/clauses.json"))
    doc["method"] = method
    return doc


@pytest.mark.parametrize("method", ["outline", "parts_only", "table_rows", "webpage"])
def test_phase2_methods_pass_the_clauses_schema(method: str) -> None:
    schema = load_json(CONTRACTS / "clauses.schema.json")
    assert Draft202012Validator(schema).is_valid(_clauses(method))
    assert ClauseMethod(method).value == method


def test_reader_keeps_a_method_it_does_not_know() -> None:
    """A newer writer may add a value; the model reads it as a plain string (D-074)."""
    model = schemas.parse(schemas.ClausesFile, _clauses("some_future_method"))
    assert model.method == "some_future_method"
    schema = load_json(CONTRACTS / "clauses.schema.json")
    assert not Draft202012Validator(schema).is_valid(_clauses("some_future_method"))


def test_old_1_0_files_still_pass() -> None:
    for name in ("clauses", "report", "clause_rules", "sources"):
        old = load_json(CONTRACTS / "examples/history" / (name + "@1.0.json"))
        schema = load_json(CONTRACTS / (name + ".schema.json"))
        assert Draft202012Validator(schema).is_valid(old), name
        # sources is 1.2 since Q10 (doc row `replaces`)
        assert schemas.schema_version_of(name + ".schema.json") in ("1.1", "1.2")


def test_report_compared_table_is_optional_and_typed() -> None:
    schema = load_json(CONTRACTS / "report.schema.json")
    report = load_json(CONTRACTS / "examples/report.json")
    ok = dict(report, compared_table={"found": True, "blocks": 3, "article_lines": 5})
    bad = dict(report, compared_table={"found": "yes"})
    assert Draft202012Validator(schema).is_valid(ok)
    assert not Draft202012Validator(schema).is_valid(bad)


def test_new_number_sequences() -> None:
    assert {"upper_letters", "roman"} <= {s.value for s in NumberSequence}

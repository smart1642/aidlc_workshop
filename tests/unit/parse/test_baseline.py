"""General-rule fallback `method: baseline` (07-parse-ingest-kb.md 15, Q07 · PI-18, D-040)."""

from __future__ import annotations

from typing import Any

import pytest

from ingest.parse import pipeline
from tests.unit.parse import fixtures as fx
from tests.unit.parse.pdfgen import make_pdf
from tests.unit.parse.test_pipeline import THRESHOLDS, _inp, _parse, _schema_ok

PLAIN = make_pdf(
    [[(700, "Storage rules"), (680, "Materials are kept in a dry room."), (660, "Records stay.")]]
)


def _keys(out: pipeline.ParseOutput) -> list[str]:
    assert out.clauses_doc is not None
    return [c["clause_key"] for c in out.clauses_doc["clauses"]]


def test_a_clause_drop_is_split_again_with_the_number_chain(rules: Any) -> None:
    # law_cfr finds no section in a numbered guide: 0 clauses -> the numbered chain
    row = {"parse": {"method": "law_cfr"}, "expected_clauses": 8}
    out = _parse(_inp(fx.english_pdf(), "EMA", "EMA-GMP-CH5", row=row), rules)
    _schema_ok(out)
    assert out.method == "baseline"
    assert out.clauses_doc is not None
    assert out.clauses_doc["method"] == "baseline"
    assert out.report["method"] == "baseline"
    assert _keys(out) == fx.ENGLISH_KEYS
    assert ("rules_mismatch", "baseline") in out.problems
    assert ("rules_mismatch", "clause_drop") not in out.problems
    assert out.status == "review"  # loaded, kept in review (D-040)


def test_without_numbers_the_fallback_is_whole(rules: Any) -> None:
    row = {"parse": {"method": "law_cfr"}, "expected_clauses": 4}
    out = _parse(_inp(PLAIN, "EMA", "EMA-GMP-CH5", row=row), rules)
    _schema_ok(out)
    assert out.method == "baseline"
    assert len(_keys(out)) == 1
    assert "Records stay." in out.clauses_doc["clauses"][0]["text"]  # type: ignore[index]


def test_a_numbered_drop_keeps_the_chain_rather_than_whole(rules: Any) -> None:
    row = {"parse": {"method": "numbered"}, "expected_clauses": 40}
    out = _parse(_inp(fx.english_pdf(), "EMA", "EMA-GMP-CH5", row=row), rules)
    assert out.method == "baseline"
    assert _keys(out) == fx.ENGLISH_KEYS


def test_no_drop_no_fallback(rules: Any) -> None:
    row = {"parse": {"method": "numbered"}, "expected_clauses": 8}
    out = _parse(_inp(fx.english_pdf(), "EMA", "EMA-GMP-CH5", row=row), rules)
    assert out.method == "numbered"
    assert not [p for p in out.problems if p[0] == "rules_mismatch"]
    # twice the expected count is left as it is (07 15: the text is all there)
    row = {"parse": {"method": "numbered"}, "expected_clauses": 4}
    out = _parse(_inp(fx.english_pdf(), "EMA", "EMA-GMP-CH5", row=row), rules)
    assert out.method == "numbered"


def test_an_empty_split_stays_a_clause_drop(rules: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    empty = pipeline.SplitResult("whole", [], "low")
    monkeypatch.setattr(pipeline, "baseline_split", lambda *a, **k: empty)
    row = {"parse": {"method": "law_cfr"}, "expected_clauses": 8}
    out = _parse(_inp(fx.english_pdf(), "EMA", "EMA-GMP-CH5", row=row), rules)
    assert out.method == "law_cfr"
    assert ("rules_mismatch", "clause_drop") in out.problems


@pytest.mark.parametrize(
    ("count", "expected", "result"),
    [
        (0, None, True),
        (0, 10, True),
        (4, 10, True),
        (5, 10, False),
        (1, None, False),
        (30, 10, False),
    ],
)
def test_dropped_boundaries(count: int, expected: int | None, result: bool) -> None:
    assert pipeline.dropped(count, expected, THRESHOLDS) is result

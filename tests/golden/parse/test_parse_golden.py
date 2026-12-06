"""Parse golden set (Q07 · EV-10): `make golden` = parse-ci. No AWS, no kordoc process, no Textract.

The cases are the folders next to this file (`dev/`, `holdout/`, see eval/parse_ci.py). A case
below a `parse.gold.*` value, or a mean boundary F1 below `parse.gold.boundary_f1_min`, fails.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from eval import parse_ci

ROOT = Path(__file__).resolve().parent
CASES = parse_ci.case_dirs(ROOT)


@pytest.fixture(scope="module")
def run() -> tuple[list[parse_ci.CaseResult], list[str]]:
    return parse_ci.run_all(ROOT)


def test_there_are_cases() -> None:
    assert CASES, "no parse golden case under " + str(ROOT)


@pytest.mark.parametrize("case", CASES, ids=lambda p: p.parent.name + "/" + p.name)
def test_case_meets_the_parse_gold_values(
    case: Path, run: tuple[list[parse_ci.CaseResult], list[str]]
) -> None:
    results, _ = run
    (result,) = [r for r in results if r.name == case.parent.name + "/" + case.name]
    assert not result.problems, result.name + ": " + "; ".join(result.problems)


def test_mean_boundary_f1(run: tuple[list[parse_ci.CaseResult], list[str]]) -> None:
    _, overall = run
    assert not overall, "; ".join(overall)

"""eval/parse_ci.py: the parse golden runner fails below the `parse.gold.*` values (Q07 · EV-10)."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

import yaml

from eval import parse_ci
from rqa_common.errors import ForbiddenError, InvalidError
from tests.unit.helpers import REPO_ROOT

GOLDEN = REPO_ROOT / "tests/golden/parse"
CASE = GOLDEN / "dev/ema-guideline-pdf"


def _tree(tmp_path: Path, case: Path = CASE) -> Path:
    root = tmp_path / "parse"
    shutil.copytree(case, root / "dev" / case.name)
    return root


def _edit(path: Path, change: Any) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def _whole(case: dict[str, Any]) -> None:
    """As if the split rules stopped matching: one clause, and no expected count to fall back on."""
    case["row"] = {"parse": {"method": "whole"}}


def _problems(root: Path) -> list[str]:
    results, overall = parse_ci.run_all(root)
    return [p for r in results for p in r.problems] + overall


def test_the_committed_cases_pass() -> None:
    cases = parse_ci.case_dirs(GOLDEN)
    assert len(cases) >= 6  # 12-eval 1.3: 6-8 cases
    assert {c.parent.name for c in cases} == {"dev", "holdout"}
    assert _problems(GOLDEN) == []
    for case in cases:
        assert parse_ci.load_case(case)["origin"] == "synthetic"  # D-101: no excerpt yet


def test_a_split_rule_change_that_breaks_boundaries_fails(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    # as if the numbered rules stopped matching: the whole document becomes one clause
    _edit(
        root / "dev/ema-guideline-pdf/case.yaml",
        _whole,
    )
    problems = _problems(root)
    assert any(p.startswith("boundary f1 ") for p in problems)
    assert any(p.startswith("missing clause keys: ") for p in problems)
    assert any(p.startswith("mean boundary f1 ") for p in problems)


def test_with_an_expected_count_the_baseline_fallback_rescues_the_split(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _edit(
        root / "dev/ema-guideline-pdf/case.yaml",
        lambda d: d["row"].update(parse={"method": "whole"}),
    )
    results, overall = parse_ci.run_all(root)
    assert results[0].result["method"] == "baseline"  # 07 15: clause drop -> number chain
    assert results[0].problems == []
    assert overall == []


def test_wrong_answers_fail(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    expected = root / "dev/ema-guideline-pdf/expected.yaml"

    def change(d: dict[str, Any]) -> None:
        d["clauses"][1]["merged_cells"] = True
        d["clauses"][2]["text_sha"] = "sha256:" + "0" * 64
        d["scan_pages"] = [9]

    _edit(expected, change)
    problems = _problems(root)
    assert any(p.startswith("table shape differs: ") for p in problems)
    assert any(p.startswith("body match ") for p in problems)
    assert "scan pages without clause text: 9" in problems


def test_scan_case_needs_its_ocr_file(tmp_path: Path) -> None:
    root = _tree(tmp_path, GOLDEN / "holdout/scan-mixed-pdf")
    _edit(root / "dev/scan-mixed-pdf/case.yaml", lambda d: d.pop("ocr"))
    problems = _problems(root)
    assert "scan pages without clause text: 2" in problems


def test_empty_tree_and_bad_case_files(tmp_path: Path) -> None:
    assert parse_ci.run_all(tmp_path)[1] == ["no parse golden case under " + str(tmp_path)]
    root = _tree(tmp_path)
    case = root / "dev/ema-guideline-pdf"
    _edit(case / "case.yaml", lambda d: d.update(origin="copied"))
    with pytest.raises(InvalidError, match="origin"):
        parse_ci.load_case(case)
    _edit(case / "case.yaml", lambda d: d.update(origin="synthetic", doc_id=""))
    with pytest.raises(InvalidError, match="missing doc_id"):
        parse_ci.load_case(case)
    _edit(case / "case.yaml", lambda d: d.update(doc_id="EMA-VIRTUAL-CH7"))
    (case / "source.txt").write_text("second source", encoding="utf-8")
    with pytest.raises(InvalidError, match="exactly one"):
        parse_ci.load_case(case)
    (case / "source.txt").unlink()
    (case / "case.yaml").write_text("- a list\n", encoding="utf-8")
    with pytest.raises(InvalidError, match="not a mapping"):
        parse_ci.load_case(case)


def test_fixture_files_stay_inside_the_case(tmp_path: Path) -> None:
    root = _tree(tmp_path, GOLDEN / "dev/mfds-notice-hwpx")
    case = root / "dev/mfds-notice-hwpx"
    _edit(case / "case.yaml", lambda d: d.update(kordoc="../../../outside.json"))
    with pytest.raises(ForbiddenError):
        parse_ci.run_all(root)


def test_cli_exit_codes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    root = _tree(tmp_path)
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(REPO_ROOT))
    monkeypatch.chdir(tmp_path)
    assert parse_ci.main(["--root", "parse"]) == 0
    _edit(
        root / "dev/ema-guideline-pdf/case.yaml",
        _whole,
    )
    assert parse_ci.main(["--root", "parse"]) == 1
    assert "FAIL dev/ema-guideline-pdf" in capsys.readouterr().out


def test_make_golden_fails_on_a_case_below_the_values(tmp_path: Path) -> None:
    """The pytest file parse-ci runs exits non-zero on a below-standard case (and 0 otherwise)."""
    root = _tree(tmp_path)
    shutil.copy(GOLDEN / "test_parse_golden.py", root / "test_parse_golden.py")
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-c",
           str(REPO_ROOT / "pyproject.toml"), str(root)]  # fmt: skip
    ok = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=False)  # noqa: S603
    assert ok.returncode == 0, ok.stdout[-2000:]
    _edit(
        root / "dev/ema-guideline-pdf/case.yaml",
        _whole,
    )
    bad = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=False)  # noqa: S603
    assert bad.returncode == 1, bad.stdout[-2000:]
    assert "boundary f1" in bad.stdout

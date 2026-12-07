"""Static checks of .github/workflows/parse-ci.yml (Q07, 07-parse-ingest-kb.md 15, D-007)."""

from __future__ import annotations

import re
from typing import Any

import yaml

from tests.unit.helpers import REPO_ROOT

WF = REPO_ROOT / ".github/workflows/parse-ci.yml"


def _load(path: Any) -> dict[Any, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _uses(path: Any) -> set[str]:
    return set(re.findall(r"uses:\s*(\S+@[0-9a-f]{40})", path.read_text(encoding="utf-8")))


def test_runs_on_parser_rule_contract_and_golden_changes_only() -> None:
    wf = _load(WF)
    on = wf[True]  # YAML 1.1 reads the `on` key as True
    paths = on["pull_request"]["paths"]
    for want in ("ingest/parse/**", "config/clause_rules.yaml", "contracts/**", "tests/golden/**"):
        assert want in paths
    assert "push" not in on  # a path-filtered workflow is not a required check (D-007)


def test_read_only_and_pinned_like_ci() -> None:
    wf = _load(WF)
    assert wf["permissions"] == {"contents": "read"}
    assert _uses(WF)
    assert _uses(WF) <= _uses(REPO_ROOT / ".github/workflows/ci.yml")  # the same Action SHAs
    steps = wf["jobs"]["golden"]["steps"]
    assert [s.get("run") for s in steps if "run" in s] == ["make sync", "make golden"]
    assert "secrets" not in WF.read_text(encoding="utf-8")  # no AWS, no credentials


def test_make_golden_runs_the_golden_folder_only() -> None:
    make = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    target = make.split("\ngolden:", 1)[1].split("\n\n", 1)[0]
    assert "pytest" in target
    assert "tests/golden/parse" in target
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    testpaths = re.search(r"testpaths = \[(.*)\]", pyproject)
    assert testpaths is not None
    assert "tests/golden" not in testpaths.group(1)  # make test leaves it out (D-102)

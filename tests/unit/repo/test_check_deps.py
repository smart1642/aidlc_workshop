"""scripts/check_deps.py: licence and forbidden-package gate (03-architecture.md 2.4)."""

from __future__ import annotations

import importlib.util
from email.message import Message
from types import ModuleType
from typing import Any

import pytest

from tests.unit.helpers import REPO_ROOT


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_deps", REPO_ROOT / "scripts/check_deps.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_deps = _load()


class FakeDist:
    def __init__(self, name: str, **headers: Any) -> None:
        self.metadata = Message()
        self.metadata["Name"] = name
        for key, value in headers.items():
            for item in value if isinstance(value, list) else [value]:
                self.metadata[key.replace("_", "-")] = item


@pytest.mark.parametrize(
    ("fields", "classifiers"),
    [
        ({}, ["License :: OSI Approved :: GNU General Public License v3 (GPLv3)"]),
        ({}, ["License :: OSI Approved :: GNU Affero General Public License v3"]),
        ({"License-Expression": "AGPL-3.0-only"}, []),
        ({"License-Expression": "MIT OR GPL-2.0-or-later"}, []),
        ({"License": "GPLv3"}, []),
    ],
)
def test_gpl_is_caught(fields: dict[str, str], classifiers: list[str]) -> None:
    assert check_deps.licence_problem(fields, classifiers)


@pytest.mark.parametrize(
    ("fields", "classifiers"),
    [
        ({}, ["License :: OSI Approved :: GNU Lesser General Public License v3 (LGPLv3)"]),
        ({"License-Expression": "LGPL-2.1-or-later"}, []),
        ({"License-Expression": "MIT"}, ["License :: OSI Approved :: MIT License"]),
        ({"License": "BSD-3-Clause"}, []),
        ({"License": "Long text that mentions GPL compatibility somewhere " * 3}, []),
        ({"License": None}, []),
    ],
)
def test_permissive_and_lgpl_pass(fields: dict[str, Any], classifiers: list[str]) -> None:
    assert check_deps.licence_problem(fields, classifiers) is None


def test_problems_lists_forbidden_and_gpl_packages() -> None:
    dists = [
        FakeDist("PyMuPDF", License="AGPL-3.0"),
        FakeDist("gpl_thing", Classifier=["License :: OSI Approved :: GNU General Public License"]),
        FakeDist("pydantic", License_Expression="MIT"),
    ]
    found = check_deps.problems(dists)
    assert [line.split(":")[0] for line in found] == ["gpl-thing", "pymupdf"]
    assert "forbidden package" in found[1]


def test_allow_list_skips(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(check_deps.ALLOW, "gpl-thing", "metadata is wrong, MIT in fact")
    dist = FakeDist("gpl_thing", License="GPL")
    assert check_deps.problems([dist]) == []


def test_main_on_this_environment(capsys: pytest.CaptureFixture[str]) -> None:
    assert check_deps.main() == 0
    assert "check_deps: OK" in capsys.readouterr().out


def test_main_reports_failure(monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    monkeypatch.setattr(check_deps.metadata, "distributions", lambda: [FakeDist("pymupdf")])
    assert check_deps.main() == 1
    assert "FAIL [deps] pymupdf" in capsys.readouterr().out

"""scripts/build_lambdas.py: bundle layout (03-architecture.md 3.3). No dependency install here."""

from __future__ import annotations

import importlib.util
import json
import sys
import zipfile
from pathlib import Path
from typing import Any

import pytest

from tests.unit.helpers import REPO_ROOT


def _script() -> Any:
    spec = importlib.util.spec_from_file_location(
        "build_lambdas", REPO_ROOT / "scripts/build_lambdas.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["build_lambdas"] = module
    spec.loader.exec_module(module)
    return module


def test_sources_keep_repo_paths(tmp_path: Path) -> None:
    script = _script()
    glue_out = tmp_path / "glue"
    assert script.main(["--out", str(tmp_path), "--glue-out", str(glue_out), "--sources-only"]) == 0
    assert (tmp_path / "manifest/ingest/manifest/handler.py").is_file()
    assert (tmp_path / "manifest/config/thresholds.yaml").is_file()
    assert not (tmp_path / "manifest/ingest/collect").exists()
    compare = tmp_path / "compare"
    assert (compare / "ingest/compare/handler.py").is_file()
    assert (compare / "ingest/compare/prompts/versions.lock").is_file()
    assert (compare / "glue/change_load.py").is_file()
    assert (compare / "kg/ids.py").is_file()
    assert (compare / "config/models.yaml").is_file()
    assert not (compare / "kg/tests").exists()
    guard = tmp_path / "guard"
    assert (guard / "ingest/guard/handler.py").is_file()
    assert (guard / "glue/load.py").is_file()
    assert (guard / "config/thresholds.yaml").is_file()
    assert (glue_out / "glue.json").is_file()
    root = tmp_path / "collect"
    for name in ("targets", "discover", "download", "finalize"):
        assert (root / "ingest/collect/handlers" / (name + ".py")).is_file()
    assert (root / "ingest/__init__.py").is_file()
    assert (root / "config/sources.yaml").is_file()
    assert (root / "config/runtime.aws.yaml").is_file()
    assert (root / "contracts/manifest.schema.json").is_file()
    assert not (root / "contracts/examples").exists()
    assert not list(root.rglob("__pycache__"))
    assert not (root / "config/targets_notes.md").exists()


def test_install_runs_fixed_uv_commands(tmp_path: Path, monkeypatch: Any) -> None:
    script = _script()
    calls: list[list[str]] = []
    monkeypatch.setattr(script, "_run", lambda cmd: calls.append(list(cmd)))
    (bundle,) = [b for b in script.BUNDLES if b.name == "collect"]
    script.build(bundle, tmp_path)
    assert [c[:2] for c in calls] == [["uv", "export"], ["uv", "build"], ["uv", "pip"]]
    assert calls[0][calls[0].index("--only-group") + 1] == "collect"
    assert "aarch64-manylinux_2_28" in calls[2]
    assert calls[2][calls[2].index("--python-version") + 1] == "3.12"


def test_glue_bundle_layout(tmp_path: Path) -> None:
    script = _script()
    out = script.build_glue(tmp_path / "glue", sources_only=True)
    assert (out / "load.py").read_bytes() == (REPO_ROOT / "glue/load.py").read_bytes()
    manifest = json.loads((out / "glue.json").read_text(encoding="utf-8"))
    assert manifest["script"] == "load.py"
    assert manifest["extra_py_files"] == ["rqa_glue.zip"]
    assert "pydantic==2.13.5" in manifest["additional_python_modules"]
    names = zipfile.ZipFile(out / "rqa_glue.zip").namelist()
    assert "glue/load.py" in names
    assert "kg/ids.py" in names
    assert "config/thresholds.yaml" in names
    assert "config/clause_rules.yaml" in names
    assert not [n for n in names if "/tests/" in n or "__pycache__" in n or n.endswith(".pyc")]


def test_glue_zip_is_reproducible(tmp_path: Path) -> None:
    script = _script()
    script.write_glue_zip(tmp_path / "a.zip")
    script.write_glue_zip(tmp_path / "b.zip")
    assert (tmp_path / "a.zip").read_bytes() == (tmp_path / "b.zip").read_bytes()


def test_glue_wheel_is_built_unless_sources_only(tmp_path: Path, monkeypatch: Any) -> None:
    script = _script()
    calls: list[list[str]] = []

    def fake_run(cmd: list[str]) -> None:
        calls.append(list(cmd))
        out = Path(cmd[cmd.index("--out-dir") + 1])
        (out / "rqa_common-0.1.0-py3-none-any.whl").write_bytes(b"wheel")

    monkeypatch.setattr(script, "_run", fake_run)
    out = script.build_glue(tmp_path / "glue")
    assert [c[:2] for c in calls] == [["uv", "build"]]
    manifest = json.loads((out / "glue.json").read_text(encoding="utf-8"))
    assert manifest["extra_py_files"] == ["rqa_glue.zip", "rqa_common-0.1.0-py3-none-any.whl"]


def test_glue_modules_need_exact_pins(tmp_path: Path) -> None:
    script = _script()
    (tmp_path / "common").mkdir()
    (tmp_path / "common/constraints-glue.txt").write_text("# c\n\npyyaml==6.0.3  # x\n")
    assert script.glue_modules(tmp_path) == ["pyyaml==6.0.3"]
    (tmp_path / "common/constraints-glue.txt").write_text("pydantic>=2\n")
    with pytest.raises(ValueError, match="pin every module"):
        script.glue_modules(tmp_path)

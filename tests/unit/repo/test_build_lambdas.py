"""scripts/build_lambdas.py: bundle layout (03-architecture.md 3.3). No dependency install here."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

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
    assert script.main(["--out", str(tmp_path), "--sources-only"]) == 0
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
    (bundle,) = script.BUNDLES
    script.build(bundle, tmp_path)
    assert [c[:2] for c in calls] == [["uv", "export"], ["uv", "build"], ["uv", "pip"]]
    assert calls[0][calls[0].index("--only-group") + 1] == "collect"
    assert "aarch64-manylinux_2_28" in calls[2]
    assert calls[2][calls[2].index("--python-version") + 1] == "3.12"

"""Paths and small helpers for tests/unit (Python 3.9 syntax)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = REPO_ROOT / "contracts"
EXAMPLES = CONTRACTS / "examples"


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


HISTORY = EXAMPLES / "history"


def example_files() -> list[Path]:
    """Every current contract example (ids.json is a vector file; history/ holds old versions)."""
    return sorted(
        p
        for p in EXAMPLES.rglob("*.json")
        if p.name != "ids.json" and not p.is_relative_to(HISTORY)
    )


def schema_for_example(path: Path) -> str:
    """`examples/tool_outputs/x.not_found.json` -> `tool_outputs/x.schema.json`."""
    rel = path.relative_to(EXAMPLES)
    stem = rel.name.split(".", 1)[0]
    return str(rel.with_name(stem + ".schema.json").as_posix())

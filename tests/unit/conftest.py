"""Shared fixtures for tests/unit (Python 3.9 syntax: also loaded by make test-py39)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tests.unit.helpers import EXAMPLES, REPO_ROOT, load_json


@pytest.fixture
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture
def ids_vectors() -> Any:
    return load_json(EXAMPLES / "ids.json")


@pytest.fixture(autouse=True)
def _clean_config_cache() -> Any:
    from rqa_common import config

    config.clear_cache()
    yield
    config.clear_cache()

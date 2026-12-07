"""rqa_common.lifecycle: the one place for doc_status rules (D-045 · D-099)."""

from __future__ import annotations

import pytest

from rqa_common import lifecycle
from rqa_common.errors import InvalidError

pytestmark = pytest.mark.py39


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (None, "final"),
        ("", "final"),
        ("final", "final"),
        ("withdrawn", "final"),  # a repealed document's versions stay final (D-099)
        ("superseded", "final"),  # reserved value, never written (D-102)
        ("draft", "draft"),
        ("invalid", "invalid"),
    ],
)
def test_version_status(given: object, expected: str) -> None:
    assert lifecycle.version_status(given) == expected  # type: ignore[arg-type]


def test_version_status_rejects_unknown_values() -> None:
    with pytest.raises(InvalidError):
        lifecycle.version_status("retired")


def test_loadable_and_final() -> None:
    assert lifecycle.is_loadable("final")
    assert lifecycle.is_loadable("draft")
    assert not lifecycle.is_loadable("invalid")
    assert not lifecycle.is_loadable(None)
    assert lifecycle.is_final("final")
    assert not lifecycle.is_final("draft")


def test_document_state_and_lifecycle_follow_the_repeal_date() -> None:
    assert lifecycle.document_status("2026-05-01") == "withdrawn"
    assert lifecycle.document_status(None) == "final"
    assert lifecycle.document_status("") == "final"
    assert lifecycle.lifecycle("2026-05-01") == "withdrawn"
    assert lifecycle.lifecycle(None) == "active"
    assert lifecycle.closed_row_status() == "invalid"

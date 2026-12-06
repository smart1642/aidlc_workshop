"""tools/graph/impl.py: revision_chain step fields on fake rows (SQL itself: test_tools_pg.py)."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from rqa_common.adapters.fake import FakeSql
from rqa_common.errors import InvalidError
from tests.unit.tools.rows import KEY
from tools.common import ToolDeps
from tools.graph import impl

TODAY = date(2026, 12, 6)


def _row(version: str, vf: int, vt: int, depth: int, **edge: Any) -> dict[str, Any]:
    return {
        "clause_ver_id": KEY + "@" + version,
        "version_id": version,
        "valid_from": vf,
        "valid_to": vt,
        "doc_status": "final",
        "text_sha": "sha256:" + "c" * 64,
        "window_state": "closed" if vt != 99991231 else "open",
        "version_label": None,
        "published_at": None,
        "same_text": edge.get("same_text"),
        "edge_confidence": edge.get("confidence"),
        "pair_how": edge.get("how"),
        "pair_evidence": edge.get("evidence"),
        "skipped": edge.get("skipped"),
        "depth": depth,
    }


ROWS = [
    _row("2019-01-01", 20190101, 20210301, 2),
    _row("2021-03-01", 20210301, 20240801, 1, same_text="true", confidence=0.95, how="rule"),
    _row(
        "2024-08-01",
        20240801,
        99991231,
        0,
        same_text="false",
        confidence=0.7,
        how="code",
        evidence="rule:similarity",
        skipped="1",
    ),
]


def _deps(rows: list[dict[str, Any]]) -> tuple[ToolDeps, FakeSql]:
    sql = FakeSql().on_query("WITH RECURSIVE", rows)
    return ToolDeps(sql=sql, today=lambda: TODAY), sql


def test_steps_from_old_to_new_with_computed_fields() -> None:
    deps, sql = _deps(ROWS)
    out = impl.revision_chain(deps, {"clause_key": KEY})
    steps = out["steps"]
    assert [s["change_type"] for s in steps] == ["first", "unchanged", "modified"]
    assert [s["pair_method"] for s in steps] == [None, "rule", "similarity"]
    assert [s["skipped"] for s in steps] == [0, 0, 1]
    assert [s["is_current"] for s in steps] == [False, False, True]
    assert steps[0]["edge_confidence"] is None
    assert steps[2]["edge_confidence"] == 0.7
    assert steps[2]["valid_to"] == "9999-12-31"
    assert (out["not_confirmed"], out["truncated"]) == (False, False)
    params = sql.calls[0].args["params"]
    assert params == {"clause_key": KEY, "as_of": 20261206, "strict": False, "max_depth": 20}


def test_as_of_given_is_strict_and_offset_skips_steps() -> None:
    deps, sql = _deps(ROWS)
    out = impl.revision_chain(deps, {"clause_key": KEY, "as_of": "2022-01-01", "offset": 2})
    assert len(out["steps"]) == 1
    assert sql.calls[0].args["params"]["strict"] is True
    assert impl.pair_method("llm", None) == "llm"


def test_zero_rows_and_depth_limit() -> None:
    deps, _ = _deps([])
    out = impl.revision_chain(deps, {"clause_key": KEY})
    assert (out["steps"], out["not_confirmed"]) == ([], True)
    deep = [_row("2000-01-01", 20000101, 20010101, 20, same_text="false")]
    deps, _ = _deps(deep)
    assert impl.revision_chain(deps, {"clause_key": KEY})["truncated"] is True


@pytest.mark.parametrize("args", [{}, {"clause_key": ""}, {"clause_key": KEY, "offset": -2}])
def test_invalid_arguments(args: dict[str, Any]) -> None:
    deps, _ = _deps([])
    with pytest.raises(InvalidError):
        impl.revision_chain(deps, args)

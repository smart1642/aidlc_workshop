"""kg/schema/presence.schema.json against the 08-graph.md 11.2 example and the P05 writer."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

jsonschema = pytest.importorskip("jsonschema")  # not in the Python 3.9 venv

from glue import abox_load as A  # noqa: E402
from rqa_common.adapters.fake import FakeSql  # noqa: E402

SCHEMA = json.loads(
    (Path(__file__).resolve().parents[1] / "schema" / "presence.schema.json").read_text("utf-8")
)
EXAMPLE = {
    "schema_version": "1.0",
    "generated_at": "2026-12-04T09:00:00Z",
    "run_id": "ingest-2026-12-04",
    "nodes": {"Regulation": 21, "RegulationVersion": 34, "Clause": 1873, "Agency": 7},
    "edges": {"HAS_VERSION": 34, "HAS_CLAUSE": 1873, "SUPERSEDES": 912, "REFERENCES": 0},
    "edges_draft": {"ABOUT": 0},
    "edges_by_source": {"REFERENCES": {"FDA": 0}},
    "degree_max": {"ISSUED_BY": {"out": 1, "in": 9}},
    "props": {"Clause": ["clause_key", "number", "title"]},
}


def test_schema_is_valid_and_accepts_the_example() -> None:
    jsonschema.Draft202012Validator.check_schema(SCHEMA)
    jsonschema.validate(EXAMPLE, SCHEMA)


def test_the_p05_writer_output_matches() -> None:
    sql = FakeSql()
    sql.on_query(r"FROM kg\.node", [{"label": "Clause", "n": 3}])
    sql.on_query(r"FROM kg\.edge", [{"label": "SUPERSEDES", "n": 1}])
    now = datetime(2026, 12, 10, tzinfo=timezone.utc)
    out = A.presence(sql, "ingest-2026-12-10", now)
    jsonschema.validate(out, SCHEMA)
    assert out["nodes"] == {"Regulation": 0, "RegulationVersion": 0, "Clause": 3}
    assert out["edges"] == {"HAS_VERSION": 0, "HAS_CLAUSE": 0, "SUPERSEDES": 1}


@pytest.mark.parametrize(
    "change",
    [
        {"schema_version": 1.0},
        {"run_id": "collect-2026-12-04"},
        {"nodes": {"Article": 1}},
        {"edges": {"SUPERSEDES": -1}},
        {"degree_max": {"ISSUED_BY": {"out": 1}}},
        {"extra": True},
    ],
)
def test_schema_rejects(change: dict[str, Any]) -> None:
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({**EXAMPLE, **change}, SCHEMA)

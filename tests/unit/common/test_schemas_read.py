"""Contract models read every example on 3.9 and tolerate unknown fields / enum values (D-074).

No jsonschema here (this file also runs in the 3.9 venv); tests/unit/contracts does the schema
side.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest

from rqa_common import schemas
from rqa_common.errors import InvalidError
from tests.unit.helpers import EXAMPLES, example_files, load_json, schema_for_example

pytestmark = pytest.mark.py39


def _model_for(path: Path) -> Any:
    name = schema_for_example(path)
    if name == schemas.SSE_SCHEMA:
        return None
    return schemas.CONTRACT_MODELS[name]


@pytest.mark.parametrize("path", example_files(), ids=lambda p: str(p.relative_to(EXAMPLES)))
def test_examples_parse_and_round_trip(path: Path) -> None:
    data = load_json(path)
    model = _model_for(path)
    obj = schemas.parse_sse_event(data) if model is None else schemas.parse(model, data)
    assert obj is not None
    again = type(obj).model_validate(obj.dump())
    assert again == obj


def test_unknown_field_and_enum_value_are_tolerated() -> None:
    data = load_json(EXAMPLES / "manifest.json")
    data["added_in_1_1"] = {"x": 1}
    data["schema_version"] = "1.7"
    data["trigger"] = "future-trigger"
    data["items"][0]["action"] = "future-action"
    data["items"][0]["new_field"] = True
    m = schemas.parse(schemas.Manifest, data)
    assert m.trigger == "future-trigger"
    assert "added_in_1_1" not in m.dump()


def test_unknown_sse_event_type_is_ignored() -> None:
    assert schemas.parse_sse_event({"type": "heartbeat", "ts": 1}) is None


@pytest.mark.parametrize("version", ["2.0", "1", "1.x", ""])
def test_other_major_schema_version_fails(version: str) -> None:
    data = load_json(EXAMPLES / "manifest.json")
    data["schema_version"] = version
    with pytest.raises(InvalidError):
        schemas.parse(schemas.Manifest, data)


def test_missing_required_field_names_it_in_hint() -> None:
    data = copy.deepcopy(load_json(EXAMPLES / "compose_output.json"))
    del data["cannot_answer_reason"]
    with pytest.raises(InvalidError) as info:
        schemas.parse(schemas.ComposeOutput, data)
    assert "cannot_answer_reason" in (info.value.hint or "")


def test_enum_ref_repr() -> None:
    from rqa_common.enums import Trust

    assert repr(schemas.EnumRef(Trust)) == "EnumRef(Trust)"
    assert repr(schemas.EnumRef(Trust, empty=True)) == "EnumRef(Trust, empty=True)"

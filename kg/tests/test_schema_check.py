"""kg/schema_check.py: the jsonschema subset Glue can run (08-graph.md 7 · 11.2)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from kg import schema_check
from rqa_common.errors import ConfigError

pytestmark = pytest.mark.py39

SCHEMAS = sorted((Path(__file__).resolve().parents[1] / "schema").glob("*.schema.json"))


def _load(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


@pytest.mark.parametrize("path", SCHEMAS, ids=lambda p: p.name)
def test_every_kg_schema_stays_inside_the_subset(path: Path) -> None:
    schema_check.check_schema(_load(path))


def test_unknown_keyword_is_refused() -> None:
    with pytest.raises(ConfigError, match="oneOf"):
        schema_check.check_schema({"type": "object", "oneOf": [{"type": "string"}]})
    with pytest.raises(ConfigError, match="unknown type"):
        schema_check.check_schema({"type": "text"})
    with pytest.raises(ConfigError, match="not an object"):
        schema_check.check_schema({"properties": {"a": 1}})


SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["a"],
    "additionalProperties": False,
    "$defs": {"slug": {"type": "string", "pattern": "^[a-z]+$"}},
    "properties": {
        "a": {"$ref": "#/$defs/slug"},
        "b": {"type": "array", "items": {"type": "integer", "minimum": 0}, "uniqueItems": True},
        "c": {"anyOf": [{"type": "null"}, {"enum": ["x", "y"]}]},
        "d": {"type": "object", "propertyNames": {"$ref": "#/$defs/slug"}, "minProperties": 1},
        "e": {"const": "1.0"},
        "f": {"type": "number", "maximum": 1, "minimum": 0},
        "g": {"type": "string", "minLength": 2},
        "h": {"type": "array", "minItems": 1},
    },
}


def test_valid_instance_has_no_errors() -> None:
    good = {"a": "ok", "b": [1, 2], "c": None, "d": {"k": 1}, "e": "1.0", "f": 0.5, "g": "ab"}
    assert schema_check.errors(good, SCHEMA) == []
    assert schema_check.errors({"a": "ok", "c": "x", "h": [1]}, SCHEMA) == []


@pytest.mark.parametrize(
    ("instance", "needle"),
    [
        ({}, "missing a"),
        ({"a": "OK"}, "does not match"),
        ({"a": "ok", "z": 1}, "$.z: not allowed"),
        ({"a": "ok", "b": [1, 1]}, "not unique"),
        ({"a": "ok", "b": [-1]}, "below 0"),
        ({"a": "ok", "b": [True]}, "expected integer"),
        ({"a": "ok", "c": "z"}, "no anyOf"),
        ({"a": "ok", "d": {}}, "fewer than 1 keys"),
        ({"a": "ok", "d": {"K": 1}}, "(name)"),
        ({"a": "ok", "e": 1.0}, "must be"),
        ({"a": "ok", "f": 2}, "above 1"),
        ({"a": "ok", "g": "a"}, "shorter than"),
        ({"a": "ok", "h": []}, "fewer than 1 items"),
        ([], "expected object"),
    ],
)
def test_violations_are_reported(instance: Any, needle: str) -> None:
    found = schema_check.errors(instance, SCHEMA)
    assert any(needle in e for e in found), found


def test_false_schema_and_bad_ref() -> None:
    assert schema_check.errors(1, False) == ["$: not allowed"]
    with pytest.raises(ConfigError, match="unresolved"):
        schema_check.errors("x", {"$ref": "#/$defs/none"})
    with pytest.raises(ConfigError, match="local"):
        schema_check.errors("x", {"$ref": "other.json#/a"})


def test_validate_raises_with_the_first_errors() -> None:
    with pytest.raises(ConfigError, match="thing fails its schema"):
        schema_check.validate({}, SCHEMA, "thing")
    schema_check.validate({"a": "ok"}, SCHEMA, "thing")


def test_same_verdict_as_jsonschema_on_the_samples() -> None:
    jsonschema = pytest.importorskip("jsonschema")  # not in the Python 3.9 venv
    samples: list[Any] = [
        {"a": "ok"},
        {},
        {"a": "ok", "b": [1, 1]},
        {"a": "ok", "c": "z"},
        {"a": "ok", "d": {"K": 1}},
        {"a": "ok", "f": 2},
        {"a": "ok", "z": 1},
    ]
    validator = jsonschema.Draft202012Validator(SCHEMA)
    for s in samples:
        assert (schema_check.errors(s, SCHEMA) == []) == validator.is_valid(s), s

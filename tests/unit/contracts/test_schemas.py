"""Contracts (05-contracts.md 1.1, D-026): schema files, examples and Pydantic models agree.

1. every schema is a valid draft 2020-12 schema and has at least one example;
2. every example passes its schema;
3. every example parses into its model and `dump()` passes the schema again;
4. property names, required lists and enum values of schema and model are the same.
"""

from __future__ import annotations

import re
import types
from enum import Enum
from pathlib import Path
from typing import Annotated, Any, Literal, Union, get_args, get_origin

import pytest

from rqa_common import envelope, schemas
from rqa_common.enums import values
from tests.unit.helpers import (
    CONTRACTS,
    EXAMPLES,
    REPO_ROOT,
    WEB_API,
    example_files,
    load_json,
)
from tests.unit.helpers import schema_for_example as schema_name

# Not installed in the 3.9 venv (make test-py39 collects tests/unit, then keeps py39 only).
jsonschema = pytest.importorskip("jsonschema")
Draft202012Validator = jsonschema.Draft202012Validator

SCHEMA_FILES = sorted(
    p.relative_to(CONTRACTS).as_posix()
    for p in CONTRACTS.rglob("*.schema.json")
    if not p.is_relative_to(EXAMPLES)  # examples/history/ holds copies of old versions
    and not p.is_relative_to(WEB_API)  # web API responses: web/api/tests (D-171)
)


def _schema(name: str) -> dict[str, Any]:
    return load_json(CONTRACTS / name)  # type: ignore[no-any-return]


def _validator(name: str) -> Any:
    return Draft202012Validator(_schema(name))


def _ex_id(p: Path) -> str:
    return p.relative_to(EXAMPLES).as_posix()


# --- 1. schema files ---------------------------------------------------------------------------


def test_schema_list_is_the_first_phase_set() -> None:
    assert set(SCHEMA_FILES) == {*schemas.CONTRACT_MODELS, schemas.SSE_SCHEMA}


@pytest.mark.parametrize("name", SCHEMA_FILES)
def test_schema_is_valid_and_has_example(name: str) -> None:
    schema = _schema(name)
    Draft202012Validator.check_schema(schema)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert any(schema_name(p) == name for p in example_files()), "no example for " + name


@pytest.mark.parametrize("name", SCHEMA_FILES)
def test_x_schema_version_matches_the_model_constant(name: str) -> None:
    assert _schema(name).get("x-schema-version", "1.0") == schemas.schema_version_of(name)


def test_examples_carry_the_current_version() -> None:
    for path in example_files():
        data = load_json(path)
        if isinstance(data, dict) and "schema_version" in data:
            assert data["schema_version"] == schemas.schema_version_of(schema_name(path)), path


@pytest.mark.parametrize("name", SCHEMA_FILES)
def test_schema_version_accepts_1x_only(name: str) -> None:
    schema = _schema(name)
    if name in schemas.NO_SCHEMA_VERSION_FIELD:
        assert "schema_version" not in schema["properties"]
        return
    # SSE: only `meta` carries schema_version (received 04); the other events inherit it.
    nodes = (
        [b for b in schema["oneOf"] if "schema_version" in b["properties"]]
        if "oneOf" in schema
        else [schema]
    )
    assert nodes
    for node in nodes:
        sv = Draft202012Validator(node["properties"]["schema_version"])
        assert sv.is_valid("1.0")
        assert sv.is_valid("1.12")
        assert not sv.is_valid("2.0")
        assert not sv.is_valid("1")


# --- 2/3. examples ---------------------------------------------------------------------------


@pytest.mark.parametrize("path", example_files(), ids=_ex_id)
def test_example_passes_schema_and_round_trips(path: Path) -> None:
    name = schema_name(path)
    validator = _validator(name)
    data = load_json(path)
    errors = [e.message for e in validator.iter_errors(data)]
    assert not errors, errors
    if name == schemas.SSE_SCHEMA:
        obj = schemas.parse_sse_event(data)
        assert obj is not None
    else:
        obj = schemas.parse(schemas.CONTRACT_MODELS[name], data)
    dumped = obj.dump()
    assert not [e.message for e in validator.iter_errors(dumped)]
    assert dumped == data  # examples carry no field the model drops


def test_every_sse_event_type_has_an_example() -> None:
    names = {p.name.split(".")[1] for p in EXAMPLES.glob("sse_events.*.json")}
    assert set(schemas.SSE_EVENT_MODELS) <= {n.split("_")[0] for n in names}


def test_schema_rejects_a_broken_example() -> None:
    data = load_json(EXAMPLES / "manifest.json")
    data["schema_version"] = "2.0"
    assert not _validator("manifest.schema.json").is_valid(data)


def test_envelope_helpers_write_the_envelope_contract() -> None:
    validator = _validator("envelope.schema.json")
    ok = envelope.ok({"items": [], "not_confirmed": True}, request_id="r-1")
    bad = envelope.err("NOT_FOUND", "no such clause", request_id="r-2", hint="find_anchor first")
    assert validator.is_valid(ok)
    assert validator.is_valid(bad)
    schemas.parse(schemas.Envelope, bad)


# --- 4. schema <-> model shape -------------------------------------------------------------------


def _resolve(node: dict[str, Any], root: dict[str, Any]) -> dict[str, Any]:
    while "$ref" in node:
        ref = node["$ref"]
        assert ref.startswith("#/"), ref
        target: Any = root
        for part in ref[2:].split("/"):
            target = target[part]
        node = target
    return node


def _unwrap(tp: Any) -> tuple[Any, list[Any]]:
    """Strip Optional / Annotated; return (core type, metadata)."""
    meta: list[Any] = []
    while True:
        origin = get_origin(tp)
        if origin is Annotated:
            args = get_args(tp)
            meta.extend(args[1:])
            tp = args[0]
        elif origin is Union or origin is types.UnionType:
            rest = [a for a in get_args(tp) if a is not type(None)]
            if len(rest) != 1:  # e.g. Union[float, str]: a scalar that is never an enum
                return tp, meta
            tp = rest[0]
        else:
            return tp, meta


def _enum_values(enum: type[Enum]) -> set[str]:
    return set(values(enum))  # type: ignore[arg-type]


def _compare(node: dict[str, Any], tp: Any, root: dict[str, Any], where: str) -> None:
    node = _resolve(node, root)
    core, meta = _unwrap(tp)
    refs = [m for m in meta if isinstance(m, schemas.EnumRef)]
    if "enum" in node:
        assert refs, where + ": schema has an enum, the model field has no EnumRef"
        allowed = {v for v in node["enum"] if v not in ("", None)}
        assert _enum_values(refs[0].enum) == allowed, where
        assert refs[0].empty == ("" in node["enum"]), where + ": empty flag"
        return
    assert not refs, where + ": model has an EnumRef, the schema has no enum"
    if "const" in node:
        assert get_origin(core) is Literal, where
        assert get_args(core) == (node["const"],), where
        return
    if get_origin(core) is list:
        if "items" in node:
            _compare(node["items"], get_args(core)[0], root, where + "[]")
        return
    if isinstance(core, type) and issubclass(core, schemas.Contract) and "properties" in node:
        _compare_model(node, core, root, where)


def _compare_model(
    node: dict[str, Any], model: type[schemas.Contract], root: Any, where: str
) -> None:
    props = node.get("properties", {})
    fields = model.model_fields
    assert set(props) == set(fields), where + ": " + str(set(props) ^ set(fields))
    required = {n for n, f in fields.items() if f.is_required()}
    assert set(node.get("required", [])) == required, where + ": required"
    for name, field in fields.items():
        tp: Any = field.annotation
        if field.metadata:
            tp = Annotated.__class_getitem__((tp, *field.metadata))  # type: ignore[attr-defined]
        _compare(props[name], tp, root, where + "." + name)


@pytest.mark.parametrize("name", sorted(schemas.CONTRACT_MODELS))
def test_model_matches_schema(name: str) -> None:
    root = _schema(name)
    _compare_model(root, schemas.CONTRACT_MODELS[name], root, name)


def test_sse_models_match_schema_branches() -> None:
    root = _schema(schemas.SSE_SCHEMA)
    branches = {b["title"]: b for b in root["oneOf"]}
    assert set(branches) == set(schemas.SSE_EVENT_MODELS)
    for title, model in schemas.SSE_EVENT_MODELS.items():
        _compare_model(branches[title], model, root, "sse." + title)


# --- CSV 18 columns (05-contracts.md 4) ----------------------------------------------------------


def _contract_csv_columns() -> list[str]:
    """Column names from the table in 05-contracts.md section 4 (the baseline is the source)."""
    text = (REPO_ROOT / "agent-docs/design/05-contracts.md").read_text(encoding="utf-8")
    section = text.split("## 4. ", 1)[1].split("\n## 5. ", 1)[0]
    cols: list[str] = []
    for line in section.splitlines():
        m = re.match(r"^\| (\d+) \| `([a-z_]+)` \|", line)
        if m:
            assert int(m.group(1)) == len(cols) + 1, line
            cols.append(m.group(2))
    return cols


def test_collect_result_columns_follow_the_csv_contract() -> None:
    cols = _contract_csv_columns()
    assert len(cols) == 18
    fields = list(schemas.CollectResultRow.model_fields)
    assert [n for n in fields if n not in ("schema_version", "history")] == cols
    props = list(_schema("collect_result.schema.json")["properties"])
    assert [n for n in props if n not in ("schema_version", "history")] == cols

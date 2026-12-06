"""A small JSON Schema checker for the kg/schema/*.schema.json files (08-graph.md 7 · 11.2).

Glue Python Shell has no `jsonschema` (common/constraints-glue.txt), so `tbox.load` checks the
TBox YAML and `kg/presence.json` with this subset of draft 2020-12: `type` · `enum` · `const` ·
`pattern` · `minLength` · `minimum` · `maximum` · `required` · `properties` ·
`additionalProperties` · `propertyNames` · `minProperties` · `items` · `minItems` ·
`uniqueItems` · `anyOf` · local `$ref` (`#/$defs/...`). A keyword outside the subset is refused
when the schema is read, so a schema file cannot silently ask for more than this checks
(kg/tests/test_schema_check.py runs the same files through `jsonschema` too).
Python 3.9 syntax.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from rqa_common.errors import ConfigError

KNOWN = frozenset(
    {
        "$schema",
        "$id",
        "$defs",
        "$ref",
        "title",
        "description",
        "x-schema-version",
        "type",
        "enum",
        "const",
        "pattern",
        "minLength",
        "minimum",
        "maximum",
        "required",
        "properties",
        "additionalProperties",
        "propertyNames",
        "minProperties",
        "items",
        "minItems",
        "uniqueItems",
        "anyOf",
    }
)
_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}


def check_schema(schema: Any, where: str = "#") -> None:
    """Refuse keywords outside the subset (and unknown type names) anywhere in the schema."""
    if isinstance(schema, bool):
        return
    if not isinstance(schema, Mapping):
        raise ConfigError("schema at " + where + " is not an object")
    for key, value in schema.items():
        if key not in KNOWN:
            raise ConfigError("schema keyword outside the kg subset at " + where + ": " + key)
        if key in ("properties", "$defs"):
            for name, sub in value.items():
                check_schema(sub, where + "/" + key + "/" + name)
        elif key in ("additionalProperties", "propertyNames", "items"):
            check_schema(value, where + "/" + key)
        elif key == "anyOf":
            for i, sub in enumerate(value):
                check_schema(sub, where + "/anyOf/" + str(i))
        elif key == "type":
            names = value if isinstance(value, list) else [value]
            for name in names:
                if name not in _TYPES:
                    raise ConfigError("unknown type at " + where + ": " + repr(name))


def _resolve(root: Mapping[str, Any], ref: str) -> Any:
    if not ref.startswith("#/"):
        raise ConfigError("only local $ref is supported: " + ref)
    node: Any = root
    for part in ref[2:].split("/"):
        if not isinstance(node, Mapping) or part not in node:
            raise ConfigError("unresolved $ref: " + ref)
        node = node[part]
    return node


def errors(instance: Any, schema: Any, root: Any = None, path: str = "$") -> list[str]:
    """Every violation as `path: message` (empty = valid)."""
    root = schema if root is None else root
    if schema is True:
        return []
    if schema is False:
        return [path + ": not allowed"]
    out: list[str] = []
    if "$ref" in schema:
        out += errors(instance, _resolve(root, schema["$ref"]), root, path)
    if "type" in schema:
        names = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_TYPES[n](instance) for n in names):
            return [*out, path + ": expected " + "/".join(names)]
    if "enum" in schema and instance not in schema["enum"]:
        out.append(path + ": not one of " + repr(schema["enum"]))
    if "const" in schema and instance != schema["const"]:
        out.append(path + ": must be " + repr(schema["const"]))
    if "anyOf" in schema and all(errors(instance, s, root, path) for s in schema["anyOf"]):
        out.append(path + ": matches no anyOf branch")
    if isinstance(instance, str):
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            out.append(path + ": does not match " + schema["pattern"])
        if len(instance) < schema.get("minLength", 0):
            out.append(path + ": shorter than " + str(schema["minLength"]))
    if _TYPES["number"](instance):
        if "minimum" in schema and instance < schema["minimum"]:
            out.append(path + ": below " + str(schema["minimum"]))
        if "maximum" in schema and instance > schema["maximum"]:
            out.append(path + ": above " + str(schema["maximum"]))
    if isinstance(instance, dict):
        out += _object_errors(instance, schema, root, path)
    if isinstance(instance, list):
        if len(instance) < schema.get("minItems", 0):
            out.append(path + ": fewer than " + str(schema["minItems"]) + " items")
        if schema.get("uniqueItems") and len({repr(v) for v in instance}) != len(instance):
            out.append(path + ": items are not unique")
        if "items" in schema:
            for i, item in enumerate(instance):
                out += errors(item, schema["items"], root, path + "[" + str(i) + "]")
    return out


def _object_errors(
    instance: Mapping[str, Any], schema: Mapping[str, Any], root: Any, path: str
) -> list[str]:
    out: list[str] = []
    for name in schema.get("required", []):
        if name not in instance:
            out.append(path + ": missing " + name)
    if len(instance) < schema.get("minProperties", 0):
        out.append(path + ": fewer than " + str(schema["minProperties"]) + " keys")
    props = schema.get("properties", {})
    extra = schema.get("additionalProperties", True)
    for key, value in instance.items():
        sub = path + "." + str(key)
        if "propertyNames" in schema:
            out += errors(key, schema["propertyNames"], root, sub + "(name)")
        if key in props:
            out += errors(value, props[key], root, sub)
        else:
            out += errors(value, extra, root, sub)
    return out


def validate(instance: Any, schema: Mapping[str, Any], what: str) -> None:
    """Raise ConfigError with the first violations (the TBox files are config, D-102)."""
    found = errors(instance, schema)
    if found:
        raise ConfigError(what + " fails its schema: " + "; ".join(found[:5]))

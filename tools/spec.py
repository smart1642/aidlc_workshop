"""Tool specs from tools/gateway_tools.json (05-contracts.md 8.1, 09-retrieval-agent.md 3.5).

The JSON file is the source of tool names, descriptions, input schemas and size limits. Every
entry point (the in-process wrapper, the Lambda handlers and the MCP server of Q13) uses it:

- `drop_unknown(name, args)`: argument keys not in the input schema are dropped (handler order 1);
- `check_args(name, args)`: the input schema -> InvalidError naming the field (order 2);
- `truncate(name, result, list_key, offset)`: `max_items` / `max_chars` -> `truncated` +
  `next_offset` (order 5). Only what the LLM sees is cut; code paths read in full. `get_clause`
  cuts its `text` itself (`text_chars`).
"""

from __future__ import annotations

import copy
import functools
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from rqa_common.config import bundle_path
from rqa_common.errors import ConfigError, InvalidError

SPEC_FILE = "tools/gateway_tools.json"
FIRST_PHASE_TOOLS = ("search_clauses", "get_clause", "revision_chain")
# Q13 (05-contracts.md 8.3): appended after the 1st-phase 3 in this order (prompt cache).
SECOND_PHASE_TOOLS = (
    "get_revision_history",
    "compare_versions",
    "list_sources",
    "describe_graph",
    "find_anchor",
    "graph_neighbors",
    "traverse",
)
ALL_TOOLS = FIRST_PHASE_TOOLS + SECOND_PHASE_TOOLS
TARGETS = ("rqa-tools-search", "rqa-tools-graph")


@dataclass(frozen=True)
class ToolSpec:
    name: str
    target: str
    description: str
    input_schema: Mapping[str, Any]
    output_schema: str
    max_items: int
    max_chars: int

    @property
    def gateway_name(self) -> str:
        """`{target}___{tool}`: the name behind the Gateway (Q13). Models only see `name`."""
        return self.target + "___" + self.name


GATEWAY_SEP = "___"


def split_gateway_name(full: str) -> tuple[str, str]:
    """`rqa-tools-search___search_clauses` -> (target, tool); a bare name -> ("", name).
    INVALID for an unknown tool or a target that does not own it."""
    target, sep, tool = full.rpartition(GATEWAY_SEP)
    found = spec(tool)
    if sep and target != found.target:
        raise InvalidError("tool " + tool + " is not behind target " + target, hint="tool name")
    return (target if sep else ""), tool


def for_target(target: str) -> list[ToolSpec]:
    """The specs of one Lambda target, in file order."""
    if target not in TARGETS:
        raise InvalidError("unknown tool target: " + repr(target))
    return [s for s in specs().values() if s.target == target]


def parse_specs(data: Any) -> dict[str, ToolSpec]:
    if not isinstance(data, Mapping) or not isinstance(data.get("tools"), list):
        raise ConfigError(SPEC_FILE + " needs a `tools` list")
    out: dict[str, ToolSpec] = {}
    for raw in data["tools"]:
        try:
            spec = ToolSpec(
                name=str(raw["name"]),
                target=str(raw["target"]),
                description=str(raw["description"]),
                input_schema=dict(raw["inputSchema"]),
                output_schema=str(raw["output_schema"]),
                max_items=int(raw["max_items"]),
                max_chars=int(raw["max_chars"]),
            )
        except (KeyError, TypeError, ValueError) as e:
            raise ConfigError(SPEC_FILE + ": bad tool entry: " + repr(e)) from e
        if spec.name in out:
            raise ConfigError(SPEC_FILE + ": duplicate tool " + spec.name)
        if spec.target not in TARGETS:
            raise ConfigError(SPEC_FILE + ": unknown target " + spec.target)
        out[spec.name] = spec
    return out


@functools.lru_cache(maxsize=1)
def specs() -> dict[str, ToolSpec]:
    path = bundle_path(SPEC_FILE)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ConfigError("cannot read " + SPEC_FILE, hint=str(path)) from e
    return parse_specs(data)


def spec(name: str) -> ToolSpec:
    found = specs().get(name)
    if found is None:
        raise InvalidError("unknown tool: " + repr(name), hint="one of " + ", ".join(specs()))
    return found


def drop_unknown(name: str, args: Mapping[str, Any]) -> dict[str, Any]:
    """Arguments whose key is in the input schema (top level and `filter`), None values dropped."""
    schema = spec(name).input_schema
    props: Mapping[str, Any] = schema.get("properties", {})
    out: dict[str, Any] = {}
    for key, value in args.items():
        if key not in props or value is None:
            continue
        sub = props[key].get("properties")
        if isinstance(sub, Mapping) and isinstance(value, Mapping):
            value = {k: v for k, v in value.items() if k in sub and v is not None}
        out[key] = value
    return out


@functools.lru_cache(maxsize=8)
def _validator(name: str) -> Any:
    import jsonschema

    return jsonschema.Draft202012Validator(dict(spec(name).input_schema))


def check_args(name: str, args: Mapping[str, Any]) -> None:
    """InvalidError when `args` (already dropped) break the input schema; hint = field path."""
    errors = sorted(_validator(name).iter_errors(dict(args)), key=lambda e: list(e.path))
    if errors:
        first = errors[0]
        field = ".".join(str(p) for p in first.path) or "(arguments)"
        raise InvalidError(name + ": invalid argument " + field, hint=first.message[:200])


def _size(result: Any) -> int:
    return len(json.dumps(result, ensure_ascii=False, separators=(",", ":")))


def truncate(name: str, result: dict[str, Any], list_key: str, offset: int = 0) -> dict[str, Any]:
    """Keep at most `max_items` of `result[list_key]` and `max_chars` of the JSON.

    Items are dropped from the end while the JSON is too long (at least one item stays). When
    something was cut, `truncated = true` and `next_offset` = offset + items kept.
    """
    limits = spec(name)
    out = copy.deepcopy(result)
    items = list(out.get(list_key) or [])
    total = len(items)
    kept = items[: limits.max_items]
    out[list_key] = kept
    while len(kept) > 1 and _size(out) > limits.max_chars:
        kept = kept[:-1]
        out[list_key] = kept
    cut = len(kept) < total
    out["truncated"] = bool(out.get("truncated")) or cut
    if cut:
        out["next_offset"] = offset + len(kept)
    elif "next_offset" not in out:
        out["next_offset"] = None
    return out


def text_chars(name: str, result_without_text: Any) -> int:
    """Characters of `text` that fit in `max_chars` next to the rest of the result."""
    return max(500, spec(name).max_chars - _size(result_without_text))


def clear_cache() -> None:
    specs.cache_clear()
    _validator.cache_clear()

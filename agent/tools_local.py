"""In-process tools for the Runtime (09-retrieval-agent.md 3.1, [1st phase] P06).

The Runtime imports `tools.*.impl` directly. `LocalTools` is the `ToolRegistry` (bare names,
fixed order, results cut to `max_items` / `max_chars`) and the `ClauseStore` (code path: the
whole text, no cut). The ko + en double search and its RRF merge are in `agent/retrieve.py`.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from rqa_common.enums import ErrorCode
from rqa_common.errors import ERROR_CLASSES, RqaError, UnavailableError
from tools import spec as tool_spec
from tools.common import ToolDeps
from tools.run import call_tool


class LocalTools:
    def __init__(self, deps: ToolDeps) -> None:
        self.deps = deps

    def names(self) -> list[str]:
        return list(tool_spec.specs())

    def model_specs(self) -> list[dict[str, Any]]:
        return [
            {
                "name": s.name,
                "description": s.description,
                "inputSchema": {"json": dict(s.input_schema)},
            }
            for s in tool_spec.specs().values()
        ]

    def call(self, name: str, args: Mapping[str, Any]) -> dict[str, Any]:
        return call_tool(name, args, self.deps, for_llm=True)

    def call_full(self, name: str, args: Mapping[str, Any]) -> dict[str, Any]:
        return call_tool(name, args, self.deps, for_llm=False)

    def read(self, clause_ver_id: str) -> dict[str, Any]:
        env = self.call_full("get_clause", {"clause_ver_id": clause_ver_id})
        if env["status"] != "ok":
            error = env.get("error") or {}
            raise _error_of(error)
        clause = (env.get("result") or {}).get("clause")
        if not isinstance(clause, dict):
            raise UnavailableError("get_clause returned no clause")
        return clause


def _error_of(error: Mapping[str, Any]) -> RqaError:
    """An error envelope back to the exception of its code (unknown code -> UNAVAILABLE)."""
    try:
        cls = ERROR_CLASSES[ErrorCode(str(error.get("code")))]
    except ValueError:
        cls = UnavailableError
    hint = error.get("hint")
    return cls(str(error.get("message") or "tool error"), hint=str(hint) if hint else None)

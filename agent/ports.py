"""Agent-only ports (09-retrieval-agent.md 3.1, D-062). Not in `rqa_common.ports`.

- `ClauseStore`: full clause records (the `get_clause` result shape, whole text) for the evidence
  step and the citation check. [1st phase] the in-process `get_clause`; [2nd phase] the Gateway.
- `ToolRegistry`: the tools the router sees. Models and logs see bare names; only a Gateway call
  (Q13) adds the `{target}___` prefix.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ClauseStore(Protocol):
    def read(self, clause_ver_id: str) -> dict[str, Any]:
        """The clause record; RqaError (NOT_FOUND, UNAVAILABLE ...) when it cannot be read."""
        ...


@runtime_checkable
class ToolRegistry(Protocol):
    def names(self) -> list[str]: ...

    def model_specs(self) -> list[dict[str, Any]]:
        """`[{name, description, inputSchema: {json: …}}]` in the fixed order of the spec file."""
        ...

    def call(self, name: str, args: Mapping[str, Any]) -> dict[str, Any]:
        """Envelope of one call, cut to what an LLM may see."""
        ...

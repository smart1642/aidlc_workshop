"""`rqa-tools-search` Lambda: the AgentCore Gateway target of the search tools (Q13 AG-09).

The tools of this target are the `target: rqa-tools-search` entries of tools/gateway_tools.json;
the call itself is tools/gateway.py `handle` (09-retrieval-agent.md 3.5 handler order).
"""

from __future__ import annotations

from typing import Any

from rqa_common.envelope import Envelope
from tools.gateway import deps_from_env, handle

TARGET = "rqa-tools-search"


def handler(event: Any, context: Any = None) -> Envelope:  # pragma: no cover - AWS deps
    return handle(TARGET, event, context, deps_from_env())

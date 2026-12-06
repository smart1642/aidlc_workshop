"""SSE frames of 05-contracts.md 5.1: `event: {type}\\ndata: {json}\\n\\n`.

The Runtime writes the frames itself (the AgentCore SDK frames a generator as `data:` only), so
FastAPI can relay them byte for byte (P07). `: ping` comments are FastAPI's job (11-web.md).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from typing import Any

END_TYPES = frozenset({"final", "abort", "error"})


def frame(event: dict[str, Any]) -> str:
    data = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
    return "event: " + str(event["type"]) + "\ndata: " + data + "\n\n"


def frames(events: Iterable[dict[str, Any]]) -> Iterator[str]:
    for event in events:
        yield frame(event)


def parse(text: str) -> list[dict[str, Any]]:
    """Frames -> events (comment lines skipped). Tests and the P07 fake Runtime use it."""
    out: list[dict[str, Any]] = []
    for block in text.split("\n\n"):
        event_type, data = None, None
        for line in block.splitlines():
            if line.startswith(":"):
                continue
            if line.startswith("event: "):
                event_type = line[len("event: ") :]
            elif line.startswith("data: "):
                data = json.loads(line[len("data: ") :])
        if data is not None:
            if event_type is not None and data.get("type") != event_type:
                raise ValueError("event name and data.type differ: " + event_type)
            out.append(data)
    return out

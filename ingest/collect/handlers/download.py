"""`rqa-collect-download` (06-collect-dates.md 6.3): one document item = one call.

The first request already waited `wait_s` in the state machine's Wait state; a second request
in the same call (the link step, a retry) waits here. Application failures come back as the
result `status`; only Lambda-level errors reach the state machine's Retry/Catch.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..pipeline import process_item
from .deps import Deps, from_env


def run(event: Mapping[str, Any], deps: Deps) -> dict[str, Any]:
    ctx = deps.context(
        str(event["run_id"]),
        str(event.get("trigger") or "manual"),
        str(event["source"]),
        with_api=bool(event.get("api_kind")),
    )
    return process_item(ctx, event)


def handler(event: Mapping[str, Any], context: Any = None) -> dict[str, Any]:
    return run(event, from_env())

"""The Gateway side of a tool Lambda (09-retrieval-agent.md 3.5 · 10, Q13 AG-09 · AG-10).

AgentCore Gateway calls a Lambda target with the tool arguments as the event and the tool name
`<target>___<tool>` in `context.client_context.custom["bedrockAgentCoreToolName"]`.
TODO(확인 필요, H-42): whether and where the Gateway passes the caller's token claims to a
Lambda target; until the deploy check they are read from `bedrockAgentCoreClaims` (custom
context) when present and are otherwise None. Claims only feed `check_limits` (R07 seam); the
role decision itself is Cedar's (P1 · P2), never the tool's.

`handle(target, event, context, deps)`: the tool must be one of this target's (`spec.for_target`)
-> `call_tool(for_llm=True)` (drop unknown keys -> check_limits -> input schema -> impl -> size
cut) -> the envelope. A bad request (no tool name, other target) is an INVALID envelope, never an
exception, so the Gateway always gets a contract answer.

`deps_from_env()` builds the ports once per container: the readonly Data API (`rqa/aurora-readonly`,
moved here from the Runtime, D-079), the KB / rerank / registry adapters of the runtime profile and
the `kg/presence.json` cache (S3, then the bundle copy).
"""

from __future__ import annotations

import functools
import json
from collections.abc import Mapping
from typing import Any

from rqa_common.envelope import Envelope, wrap
from rqa_common.errors import ConfigError, InvalidError
from rqa_common.logging import get_logger
from tools import spec as tool_spec
from tools.common import ToolDeps
from tools.run import call_tool

TOOL_NAME_KEY = "bedrockAgentCoreToolName"
CLAIMS_KEY = "bedrockAgentCoreClaims"  # TODO(확인 필요, H-42): the real key, if any
_log = get_logger("tools.gateway")


def _custom(context: Any) -> Mapping[str, Any]:
    client = getattr(context, "client_context", None)
    custom = getattr(client, "custom", None)
    return custom if isinstance(custom, Mapping) else {}


def _claims(custom: Mapping[str, Any]) -> dict[str, Any] | None:
    raw = custom.get(CLAIMS_KEY)
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return None
    return dict(raw) if isinstance(raw, Mapping) else None


def request_of(
    target: str, event: Any, context: Any
) -> tuple[str, dict[str, Any], dict[str, Any] | None]:
    """(tool, arguments, claims) of one Gateway call. INVALID for a missing or foreign tool."""
    custom = _custom(context)
    full = custom.get(TOOL_NAME_KEY)
    if not isinstance(full, str) or not full:
        raise InvalidError("no tool name in the Gateway context", hint=TOOL_NAME_KEY)
    _target, tool = tool_spec.split_gateway_name(full)
    if tool not in {s.name for s in tool_spec.for_target(target)}:
        raise InvalidError("tool " + tool + " is not served by " + target, hint="tool name")
    if event is None:
        event = {}
    if not isinstance(event, Mapping):
        raise InvalidError("tool arguments must be an object", hint="arguments")
    return tool, dict(event), _claims(custom)


@wrap
def _refuse(error: InvalidError) -> dict[str, Any]:
    raise error


def handle(target: str, event: Any, context: Any, deps: ToolDeps) -> Envelope:
    """One Gateway call -> the envelope (ok or error; never raises)."""
    try:
        tool, args, claims = request_of(target, event, context)
    except InvalidError as e:
        return _refuse(e)
    env = call_tool(tool, args, deps, for_llm=True, claims=claims)
    _log.event("tool_call", target=target, tool=tool, status=env["status"],
               error_code=(env.get("error") or {}).get("code"))  # fmt: skip
    return env


@functools.lru_cache(maxsize=1)
def deps_from_env() -> ToolDeps:  # pragma: no cover - needs AWS (the tool Lambda)
    from kg.presence import PresenceCache
    from rqa_common import ports, s3keys
    from rqa_common.aurora import DataApi
    from rqa_common.config import bundle_path, settings, thresholds

    s = settings()
    rt = ports.runtime()
    limits = thresholds()
    readonly = DataApi(
        s.aurora_cluster_arn,
        s.aurora_readonly_secret_arn,
        s.aurora_database,
        resume_retries=limits.get_int("aurora.resume_retries"),
    )
    store = rt.object_store
    if store is None:
        raise ConfigError("the tool Lambda needs an object_store adapter (kg/presence.json)")
    copy = bundle_path(s3keys.PRESENCE_KEY)
    presence = PresenceCache(
        lambda: store.get(s3keys.PRESENCE_KEY),
        limits.get_float("kg.presence_ttl_s"),
        fallback=copy.read_bytes if copy.is_file() else None,
    )
    rerank = rt.rerank if s.environ.get("RQA_RERANK_MODEL_ARN") else None
    return ToolDeps(
        sql=readonly,
        kb=rt.vector_search,
        rerank=rerank,
        registry=rt.registry,
        presence=presence.get,
    )

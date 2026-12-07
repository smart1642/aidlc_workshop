"""`LLM` port on Amazon Bedrock Converse (09-retrieval-agent.md 7, D-096 · D-117, P06).

- The model comes from `rqa_common.models.get_model(node)` (SSM `/rqa/models/{node}`, allow list,
  `config/models.yaml` fallback). No model ID in code.
- No sampling parameters (`temperature`, `top_p`, `top_k`). `effort` goes in
  `additionalModelRequestFields` under EFFORT_FIELD (the field name is checked at the first deploy,
  HANDOFF H-78).
- No retries in the client (`max_attempts = 1`): the agent never runs the same call twice on its
  own (09 6); the read timeout is the node's `agent.llm_timeout_s`.
- `structured(schema)`: one strict tool `emit` with `tool_choice: auto` and a system line asking
  to call it (the fallback route of 7; the native structured output of Bedrock is not used until
  it is confirmed, H-78). The result is the tool input plus `_stop_reason` and `_usage`; the
  caller checks the schema (agent/nodes.py).
- AWS errors become rqa errors (`from_boto`: throttling -> THROTTLED, access -> FORBIDDEN, ...).
"""

from __future__ import annotations

import json
from typing import Any, Callable, Optional

from rqa_common.config import settings, thresholds
from rqa_common.errors import from_boto
from rqa_common.models import ModelCfg, get_model

EFFORT_FIELD = "output_config"
EMIT_TOOL = "emit"
EMIT_SYSTEM = (
    "Answer only by calling the tool `emit` once. Its input is the whole answer and must match "
    "the tool's input schema."
)
REFUSAL_STOPS = ("refusal", "guardrail_intervened", "content_filtered")


def _client(region: Optional[str], timeout_s: float) -> Any:  # pragma: no cover - boto3
    import boto3
    from botocore.config import Config

    config = Config(
        retries={"max_attempts": 1, "mode": "standard"},
        read_timeout=max(1, int(timeout_s)),
        connect_timeout=5,
    )
    return boto3.client("bedrock-runtime", region_name=region or None, config=config)


class BedrockLLM:
    def __init__(
        self,
        client: Any = None,
        models: Optional[Callable[[str], ModelCfg]] = None,
        region: Optional[str] = None,
    ) -> None:
        self._client = client
        self._models = models or get_model
        self._region = region  # read from RQA_REGION only when a client is built

    def _get_client(self, node: str) -> Any:
        if self._client is not None:
            return self._client
        timeout = (
            thresholds().get_float("agent.llm_timeout_s." + node)
            if node
            in (
                "query",
                "router",
                "compose",
            )
            else 30.0
        )
        return _client(self._region or settings().region, timeout)

    def _request(
        self,
        node: str,
        messages: list[dict[str, Any]],
        system: Optional[str],
        max_tokens: int,
        tool_config: Optional[dict[str, Any]],
    ) -> dict[str, Any]:
        cfg = self._models(node)
        request: dict[str, Any] = {
            "modelId": cfg.bedrock_model_id,
            "messages": messages,
            "inferenceConfig": {"maxTokens": int(cfg.max_tokens or max_tokens)},
        }
        if system:
            request["system"] = [{"text": system}]
        if tool_config:
            request["toolConfig"] = tool_config
        if cfg.effort:
            request["additionalModelRequestFields"] = {EFFORT_FIELD: {"effort": cfg.effort}}
        return request

    def _call(self, node: str, request: dict[str, Any]) -> dict[str, Any]:
        try:
            response: dict[str, Any] = self._get_client(node).converse(**request)
        except Exception as e:
            raise from_boto(e) from e
        return response

    def converse(
        self,
        node: str,
        messages: list[dict[str, Any]],
        *,
        system: Optional[str] = None,
        tools: Optional[list[dict[str, Any]]] = None,
        response_schema: Optional[dict[str, Any]] = None,
        max_tokens: int = 2048,
    ) -> dict[str, Any]:
        """One Converse call; the response as Bedrock gives it (`output`, `stopReason`, `usage`)."""
        if response_schema is not None:
            return self.structured(
                node, messages, response_schema, system=system, max_tokens=max_tokens
            )
        tool_config = {"tools": tools} if tools else None
        return self._call(node, self._request(node, messages, system, max_tokens, tool_config))

    def structured(
        self,
        node: str,
        messages: list[dict[str, Any]],
        schema: dict[str, Any],
        *,
        system: Optional[str] = None,
        max_tokens: int = 2048,
    ) -> dict[str, Any]:
        tool_config = {
            "tools": [
                {
                    "toolSpec": {
                        "name": EMIT_TOOL,
                        "description": "Return the answer as structured data.",
                        "inputSchema": {"json": schema},
                        "strict": True,
                    }
                }
            ],
            "toolChoice": {"auto": {}},
        }
        full_system = (system + "\n\n" + EMIT_SYSTEM) if system else EMIT_SYSTEM
        response = self._call(
            node, self._request(node, messages, full_system, max_tokens, tool_config)
        )
        return parse_structured(response)


def parse_structured(response: dict[str, Any]) -> dict[str, Any]:
    """The `emit` input (or JSON text) + `_stop_reason` / `_usage`; `{}` + reason when none."""
    stop = str(response.get("stopReason") or "")
    meta: dict[str, Any] = {"_usage": response.get("usage") or {}}
    if stop in REFUSAL_STOPS:
        return {**meta, "_stop_reason": "refusal"}
    if stop == "max_tokens":
        return {**meta, "_stop_reason": "max_tokens"}
    content = ((response.get("output") or {}).get("message") or {}).get("content") or []
    for block in content:
        use = block.get("toolUse") if isinstance(block, dict) else None
        if use and use.get("name") == EMIT_TOOL and isinstance(use.get("input"), dict):
            return {**use["input"], **meta, "_stop_reason": stop or None}
    text = "".join(str(b.get("text", "")) for b in content if isinstance(b, dict))
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        try:
            data = json.loads(text[start : end + 1])
        except ValueError:
            data = None
        if isinstance(data, dict):
            return {**data, **meta, "_stop_reason": stop or None}
    return {**meta, "_stop_reason": "no_output"}

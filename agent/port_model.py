"""Strands `Model` over the `LLM` port (09-retrieval-agent.md 1.1 · 7, D-117).

The router is a Strands `Agent`, but every model call goes through `LLM.converse("router", ...)`:
the Bedrock adapter in AWS, the fake or a replay file locally. So the port stays the only way
to a model (counted, timed, recorded), and the router runs the same with the fake model.

Before each call the budget is checked (router deadline, LLM calls minus the ones kept for the
later nodes: compose 2 + evaluate 2 since Q12, D-102).
When it is used up the call is not made: the model "answers" with an empty end_turn, which ends
the Strands loop cleanly; the flow then composes with what it has (1.2).
"""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator, AsyncIterable, Callable
from typing import Any, TypeVar

from pydantic import BaseModel
from strands.models.model import Model

from agent.state import ROUTER_RESERVED_LLM_CALLS, Budget
from rqa_common.ports import LLM

T = TypeVar("T", bound=BaseModel)
STOP_TEXT = '{"used": [], "notes": "budget"}'


def to_stream(response: dict[str, Any]) -> list[dict[str, Any]]:
    """A Converse response -> Strands stream events (text and toolUse blocks)."""
    message = (response.get("output") or {}).get("message") or {}
    events: list[dict[str, Any]] = [{"messageStart": {"role": message.get("role", "assistant")}}]
    for block in message.get("content") or []:
        if "toolUse" in block:
            use = block["toolUse"]
            events.append(
                {
                    "contentBlockStart": {
                        "start": {"toolUse": {"toolUseId": use["toolUseId"], "name": use["name"]}}
                    }
                }
            )
            events.append(
                {"contentBlockDelta": {"delta": {"toolUse": {"input": json.dumps(use["input"])}}}}
            )
        elif "text" in block:
            events.append({"contentBlockDelta": {"delta": {"text": block["text"]}}})
        else:
            continue
        events.append({"contentBlockStop": {}})
    events.append({"messageStop": {"stopReason": response.get("stopReason", "end_turn")}})
    usage = response.get("usage")
    if usage:
        events.append({"metadata": {"usage": usage, "metrics": {"latencyMs": 0}}})
    return events


class PortModel(Model):
    """A Strands model that calls `llm.converse(node, ...)` within the request budget."""

    def __init__(
        self,
        llm: LLM,
        budget: Budget,
        *,
        node: str = "router",
        max_tokens: int = 4000,
        on_response: Callable[[dict[str, Any]], None] | None = None,
        reserve: int = ROUTER_RESERVED_LLM_CALLS,
    ) -> None:
        self.llm = llm
        self.budget = budget
        self.node = node
        self.config: dict[str, Any] = {"max_tokens": max_tokens}
        self.on_response = on_response
        self.reserve = reserve
        self.stopped_by_budget = False

    def update_config(self, **model_config: Any) -> None:
        self.config.update(model_config)

    def get_config(self) -> Any:
        return dict(self.config)

    def structured_output(
        self, output_model: type[T], prompt: Any, system_prompt: str | None = None, **kwargs: Any
    ) -> AsyncGenerator[dict[str, T | Any], None]:
        raise NotImplementedError("structured output goes through LLM.structured (D-096)")

    def _allowed(self) -> bool:
        return self.budget.router_open() and self.budget.llm_left(self.reserve)

    async def stream(
        self,
        messages: Any,
        tool_specs: list[Any] | None = None,
        system_prompt: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterable[Any]:
        if not self._allowed():
            self.stopped_by_budget = True
            response: dict[str, Any] = {
                "output": {"message": {"role": "assistant", "content": [{"text": STOP_TEXT}]}},
                "stopReason": "end_turn",
            }
        else:
            response = self.llm.converse(
                self.node,
                list(messages),
                system=system_prompt,
                tools=[{"toolSpec": s} for s in tool_specs or []] or None,
                max_tokens=int(self.config["max_tokens"]),
            )
            self.budget.count_llm(response.get("usage"), self.node)
            if self.on_response is not None:
                self.on_response(response)
        for event in to_stream(response):
            yield event

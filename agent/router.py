"""Router node: a Strands `Agent` with the 3 tools (09-retrieval-agent.md 1.1 step 4 · 4).

A new Agent per request (GR-33). Tools are `PythonAgentTool`s over `Tools` (local or Gateway);
the wrapper here enforces what the LLM may not decide:

- unknown argument keys are dropped first (also from the cache key and the query log);
- at most `agent.max_tool_calls` calls; the same tool with the same arguments returns the cached
  result and is not counted again;
- `include_draft` follows the plan; `as_of` is dropped when the plan has no date
  (`as_of_source = default`) and filled with the request `as_of` otherwise;
- every result goes back to the model inside an `<evidence-{suffix}>` block;
- `returned` (clause_ver_id -> paths) is collected from the result envelopes themselves, not from
  the router's last message; folded clauses (`dup_members[]`, Q11) are returned too, so they
  can be cited and graded.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from strands import Agent
from strands.tools.executors import SequentialToolExecutor
from strands.tools.tools import PythonAgentTool

from agent import prompts
from agent.log_fields import first_id
from agent.port_model import PortModel
from agent.retrieve import bilingual_search
from agent.sanitize import evidence_block
from agent.state import RequestState, ReturnedEntry, ToolCallLog
from agent.tools_local import Tools
from rqa_common.ports import LLM
from tools import spec as tool_spec

_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)
RETRYABLE_CODES = ("UNAVAILABLE", "THROTTLED")


def _key(name: str, args: Mapping[str, Any]) -> str:
    return name + json.dumps(args, sort_keys=True, ensure_ascii=False, default=str)


class RouterTools:
    """The tool functions the router agent calls, bound to one request."""

    def __init__(self, state: RequestState, tools: Tools) -> None:
        self.state = state
        self.tools = tools
        self.cache: dict[str, dict[str, Any]] = {}

    def _fix_args(self, name: str, args: Mapping[str, Any]) -> dict[str, Any]:
        out = dict(args)
        if self.state.as_of_source == "default":
            out.pop("as_of", None)  # no time-query filter for "today" (1.3)
        elif name in ("search_clauses", "revision_chain") or (
            name == "get_clause" and "clause_key" in out and "clause_ver_id" not in out
        ):
            out.setdefault("as_of", self.state.as_of)
        if name == "search_clauses":
            out["include_draft"] = self.state.include_draft
        return out

    def run(self, name: str, raw_args: Mapping[str, Any]) -> dict[str, Any]:
        """Envelope for the model (cached, counted, recorded)."""
        state = self.state
        args = self._fix_args(name, tool_spec.drop_unknown(name, raw_args))
        key = _key(name, args)
        if key in self.cache:
            return self.cache[key]
        if state.budget.tool_calls >= state.budget.limits.max_tool_calls:
            state.budget.hit = state.budget.hit or "tool_calls"
            return {
                "status": "error",
                "error": {
                    "code": "BUDGET",
                    "message": "tool call limit reached",
                    "retryable": False,
                },
            }
        state.budget.tool_calls += 1
        if name == "search_clauses":
            trace: dict[str, Any] = {"by": "llm"}
            env = bilingual_search(self.tools.call_full, args, state.plan, trace)
            state.search_trace.append(trace)  # evaluate reads score_source / rerank_fallback
        else:
            env = self.tools.call(name, args)
        self.cache[key] = env
        self._record(name, args, env)
        return env

    def _record(self, name: str, args: dict[str, Any], env: dict[str, Any]) -> None:
        state = self.state
        result = env.get("result") or {}
        error = env.get("error") or {}
        as_of = args.get("as_of")
        n_items: int | None = None
        if env["status"] == "ok" and name == "search_clauses":
            items = result.get("items") or []
            n_items = len(items)
            record_search_items(state, items, as_of or result.get("as_of"))
        elif env["status"] == "ok" and name == "get_clause":
            clause = result.get("clause")
            if clause:
                n_items = 1
                state.returned.setdefault(clause["clause_ver_id"], _entry()).add(
                    name, None if "clause_ver_id" in args else (as_of or state.as_of), 1.0
                )
            elif result.get("nearest_prior"):
                state.nearest_prior.append(result["nearest_prior"])
        elif env["status"] == "ok" and name == "revision_chain":
            steps = result.get("steps") or []
            n_items = len(steps)
            state.revision_steps.extend(steps)
            for step in steps:
                conf = step.get("edge_confidence")
                state.returned.setdefault(step["clause_ver_id"], _entry()).add(
                    name, None, 1.0 if conf is None else float(conf)
                )
        elif env["status"] == "ok" and name == "compare_versions":  # Q13: review kind impact
            changes = result.get("changes") or []
            n_items = len(changes)
            state.compare_results.extend(changes)
        if env["status"] != "ok":
            state.tool_errors.append(
                {"tool": name, "code": error.get("code"), "retryable": bool(error.get("retryable"))}
            )
        state.tool_log.append(
            ToolCallLog(
                name,
                _summary(args),
                "llm",
                env["status"],
                error.get("code"),
                n_items,
                why="router",
                top=first_id(result) if env["status"] == "ok" else None,
            )
        )

    def as_strands_tools(self) -> list[PythonAgentTool]:
        out: list[PythonAgentTool] = []
        for spec in self.tools.model_specs():
            name = spec["name"]

            def func(tool_use: Any, _name: str = name, **_: Any) -> dict[str, Any]:
                env = self.run(_name, tool_use.get("input") or {})
                body = json.dumps(env, ensure_ascii=False, separators=(",", ":"))
                text = evidence_block(self.state.suffix, _name, "tool_result", {}, body)
                return {
                    "toolUseId": tool_use["toolUseId"],
                    "status": "success" if env["status"] == "ok" else "error",
                    "content": [{"text": text}],
                }

            out.append(PythonAgentTool(name, spec, func))  # type: ignore[arg-type]
        return out


def record_search_items(
    state: RequestState, items: list[dict[str, Any]], as_of: str | None
) -> list[str]:
    """Put search_clauses items (and their folded members, D-082) into `returned`.

    Used by the router wrapper and the evaluate re-search; returns the clause_ver_ids that were
    not in `returned` before, in order.
    """
    new: list[str] = []
    for item in items:
        score = float(item.get("score") or 0.0)
        members = [item["clause_ver_id"]] + [
            m["clause_ver_id"] for m in item.get("dup_members") or []
        ]
        for i, cvid in enumerate(members):
            if cvid not in state.returned:
                new.append(cvid)
            entry = state.returned.setdefault(cvid, _entry())
            entry.add("search_clauses", as_of, score)
            if i == 0:
                entry.title = entry.title or _title(item)
                for no in item.get("piece_nos") or []:
                    if no not in entry.piece_nos:
                        entry.piece_nos.append(no)
    return new


def _entry() -> ReturnedEntry:
    return ReturnedEntry()


def _title(item: Mapping[str, Any]) -> str | None:
    """`section_path` last part when known, else the last part of the clause key."""
    path = item.get("section_path") or []
    if path:
        return str(path[-1])
    key = str(item.get("clause_key") or "")
    return key.rsplit("/", 1)[-1] or None


def _summary(args: Mapping[str, Any]) -> dict[str, Any]:
    """Arguments for the query log (queries cut to 200 characters)."""
    return {k: (v[:200] if isinstance(v, str) else v) for k, v in args.items()}


def parse_used(text: str) -> list[str] | None:
    """`used` of the router's last message; None when the JSON is broken (09 4)."""
    match = _JSON_RE.search(text or "")
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except ValueError:
        return None
    used = data.get("used") if isinstance(data, dict) else None
    if not isinstance(used, list):
        return None
    return [str(u) for u in used if isinstance(u, str)]


def run_router(state: RequestState, llm: LLM, tools: Tools, max_tokens: int) -> RequestState:
    prompt = prompts.load("router")
    state.prompt_versions["router"] = prompt.version
    router_tools = RouterTools(state, tools)
    model = PortModel(llm, state.budget, node="router", max_tokens=max_tokens)
    agent = Agent(
        model=model,
        tools=list[Any](router_tools.as_strands_tools()),
        system_prompt=prompt.text,
        callback_handler=None,
        retry_strategy=None,
        tool_executor=SequentialToolExecutor(),
    )
    message = json.dumps(
        {"plan": state.plan, "today": state.today, "as_of": state.as_of},
        ensure_ascii=False,
    )
    result = agent(message)
    text = "".join(
        block.get("text", "")
        for block in (result.message or {}).get("content", [])
        if isinstance(block, dict)
    )
    state.used = parse_used(text)
    return state

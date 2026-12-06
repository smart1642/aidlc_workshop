"""The Strands Graph of 6 nodes (09-retrieval-agent.md 9.1, GR-29, D-053 · D-092, Q12).

`query -> router -> evaluate -> compose -> verify -> review`, plus the one recompose loop
`verify -> compose` (09 5.1 step 8). Every node is a `CodeNode`: a Strands `MultiAgentBase`
that runs one node function `(RequestState, deps) -> None` of `agent/flow.py`. The LLM calls
stay inside the node functions (ports, budget); the graph only orders them.

- A graph is built per request (no shared state between requests, GR-33).
- Limits: `set_max_node_executions(agent.max_node_executions)` and
  `set_execution_timeout(agent.timeout_s)` next to the request budget of `agent/state.py`.
- An exception in a node does not go through Strands (it would log it as a failure): the node
  keeps it in the run context, every edge stops, and `run_graph` raises it again for the flow to
  turn into its end event (`abort` / `error`).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from strands.multiagent.base import MultiAgentBase, MultiAgentResult, Status
from strands.multiagent.graph import GraphBuilder, GraphState

from agent.state import RequestState

NodeFn = Callable[[RequestState, Any], None]
NODE_IDS = ("query", "router", "evaluate", "compose", "verify", "review")


@dataclass
class RunContext:
    """One request: the state, the ports and the first exception a node raised."""

    state: RequestState
    deps: Any
    exc: BaseException | None = None
    order: list[str] = field(default_factory=list)


class CodeNode(MultiAgentBase):
    """A graph node that runs a code function on the request state (no model of its own)."""

    def __init__(self, node_id: str, fn: NodeFn, ctx: RunContext) -> None:
        super().__init__()
        self.id = node_id
        self.fn = fn
        self.ctx = ctx

    async def invoke_async(
        self, task: Any, invocation_state: dict[str, Any] | None = None, **kwargs: Any
    ) -> MultiAgentResult:
        ctx = self.ctx
        if ctx.exc is None:
            ctx.order.append(self.id)
            try:
                self.fn(ctx.state, ctx.deps)
            except Exception as e:  # handed back to the flow by run_graph
                ctx.exc = e
        return MultiAgentResult(status=Status.COMPLETED)


def build_graph(ctx: RunContext, nodes: Mapping[str, NodeFn]) -> Any:
    """The 6-node graph over `nodes` (`NODE_IDS` -> node function)."""
    limits = ctx.state.budget.limits
    builder = GraphBuilder()
    for node_id in NODE_IDS:
        builder.add_node(CodeNode(node_id, nodes[node_id], ctx), node_id)

    def ok(_: GraphState) -> bool:
        return ctx.exc is None

    def recompose(_: GraphState) -> bool:
        return ctx.exc is None and ctx.state.recompose

    def finish(_: GraphState) -> bool:
        return ctx.exc is None and not ctx.state.recompose

    for src, dst in (
        ("query", "router"),
        ("router", "evaluate"),
        ("evaluate", "compose"),
        ("compose", "verify"),
    ):
        builder.add_edge(src, dst, condition=ok)
    builder.add_edge("verify", "compose", condition=recompose)
    builder.add_edge("verify", "review", condition=finish)
    builder.set_entry_point("query")
    builder.set_max_node_executions(limits.max_node_executions)
    builder.set_execution_timeout(limits.timeout_s)
    builder.set_graph_id("rqa-qa")
    return builder.build()


def run_graph(state: RequestState, deps: Any, nodes: Mapping[str, NodeFn]) -> RunContext:
    """Run the graph once; re-raise the first node exception. Returns the context (node order)."""
    ctx = RunContext(state=state, deps=deps)
    graph = build_graph(ctx, nodes)
    graph("rqa request " + state.request.query_id)
    if ctx.exc is not None:
        raise ctx.exc
    return ctx

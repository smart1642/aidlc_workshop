"""The Strands Graph of 6 nodes (09 9.1, Q12): node order, the recompose loop, limits and the
hand-back of node exceptions, on stub node functions (no model, no tools)."""

from __future__ import annotations

from typing import Any

import pytest

from agent.graph import NODE_IDS, run_graph
from agent.state import Limits, RequestState
from tests.unit.agent.conftest import new_state


def _nodes(calls: list[str], **special: Any) -> dict[str, Any]:
    def make(node_id: str) -> Any:
        def fn(state: RequestState, deps: Any) -> None:
            calls.append(node_id)
            if node_id in special:
                special[node_id](state)

        return fn

    return {n: make(n) for n in NODE_IDS}


def test_six_nodes_run_in_order() -> None:
    calls: list[str] = []
    ctx = run_graph(new_state(), None, _nodes(calls))
    assert calls == list(NODE_IDS)
    assert ctx.order == list(NODE_IDS)


def test_verify_loops_back_to_compose_once() -> None:
    calls: list[str] = []
    seen = {"verify": 0}

    def verify(state: RequestState) -> None:
        seen["verify"] += 1
        state.recompose = seen["verify"] == 1

    def compose(state: RequestState) -> None:
        state.recompose = False

    run_graph(new_state(), None, _nodes(calls, verify=verify, compose=compose))
    assert calls == [
        "query",
        "router",
        "evaluate",
        "compose",
        "verify",
        "compose",
        "verify",
        "review",
    ]


def test_node_exception_stops_the_graph_and_is_raised_again() -> None:
    calls: list[str] = []

    def boom(state: RequestState) -> None:
        raise KeyError("router broke")

    with pytest.raises(KeyError, match="router broke"):
        run_graph(new_state(), None, _nodes(calls, router=boom))
    assert calls == ["query", "router"]


def test_max_node_executions_stops_an_endless_loop() -> None:
    calls: list[str] = []
    state = new_state()
    state.budget.limits = Limits(**{**state.budget.limits.__dict__, "max_node_executions": 6})

    def verify(s: RequestState) -> None:
        s.recompose = True  # never settles

    run_graph(state, None, _nodes(calls, verify=verify))
    assert calls == ["query", "router", "evaluate", "compose", "verify", "compose"]
    assert "review" not in calls

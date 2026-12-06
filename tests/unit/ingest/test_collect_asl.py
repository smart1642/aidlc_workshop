"""Static checks of ingest/sfn/collect.asl.json (06-collect-dates.md 5.2): no AWS call."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any

import pytest

from tests.unit.helpers import REPO_ROOT

ASL_PATH = REPO_ROOT / "ingest/sfn/collect.asl.json"
ASL: dict[str, Any] = json.loads(ASL_PATH.read_text(encoding="utf-8"))
SUBSTITUTIONS = {
    "TargetsFunctionArn",
    "DiscoverFunctionArn",
    "DownloadFunctionArn",
    "FinalizeFunctionArn",
    "IngestStateMachineArn",
    "ReasonFunctionArn",
}


def _scopes(machine: dict[str, Any]) -> Iterator[dict[str, Any]]:
    yield machine
    for state in machine["States"].values():
        if "Iterator" in state:
            yield from _scopes(state["Iterator"])


def _next(state: dict[str, Any]) -> list[str]:
    out = [state["Next"]] if "Next" in state else []
    out += [c["Next"] for c in state.get("Catch", [])]
    out += [c["Next"] for c in state.get("Choices", [])]
    out += [state["Default"]] if "Default" in state else []
    return out


def _state(*path: str) -> dict[str, Any]:
    machine = ASL
    for name in path[:-1]:
        machine = machine["States"][name]["Iterator"]
    return dict(machine["States"][path[-1]])


@pytest.mark.parametrize("scope", list(_scopes(ASL)), ids=lambda s: s["StartAt"])
def test_every_scope_is_closed_and_reachable(scope: dict[str, Any]) -> None:
    states = scope["States"]
    assert scope["StartAt"] in states
    seen, todo = set(), [scope["StartAt"]]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        state = states[name]
        targets = _next(state)
        assert all(t in states for t in targets), name
        ends = state.get("End") or state["Type"] in ("Succeed", "Fail")
        assert targets or ends, name + " has no way out"
        todo += targets
    assert seen == set(states)


def test_state_names_follow_the_design() -> None:
    assert list(ASL["States"])[:6] == [
        "Targets",
        "Discover",
        "Download",
        "Finalize",
        "ShouldIngest",
        "StartIngest",
    ]
    assert ASL["TimeoutSeconds"] > 0


def test_only_substitutions_no_account_or_arn_literals() -> None:
    text = ASL_PATH.read_text(encoding="utf-8")
    assert set(re.findall(r"\$\{(\w+)\}", text)) == SUBSTITUTIONS
    assert not re.search(r"\d{12}", text)
    assert "arn:aws:lambda" not in text


def test_spacing_is_a_wait_state_before_each_download() -> None:
    queue = _state("Download", "SourceQueue")
    assert queue["Type"] == "Map"
    assert queue["MaxConcurrency"] == 1  # one line per source
    assert queue["ItemsPath"] == "$.items"
    wait = _state("Download", "SourceQueue", "Spacing")
    assert wait == {"Type": "Wait", "SecondsPath": "$.wait_s", "Next": "DownloadDocument"}
    assert queue["Iterator"]["StartAt"] == "Spacing"


def test_download_retry_and_catch() -> None:
    task = _state("Download", "SourceQueue", "DownloadDocument")
    assert task["Resource"] == "${DownloadFunctionArn}"
    assert task["Retry"][0]["ErrorEquals"] == [
        "Lambda.ServiceException",
        "Lambda.TooManyRequestsException",
        "States.Timeout",
    ]
    assert task["Retry"][0]["MaxAttempts"] == 3
    failed = _state("Download", "SourceQueue", "DownloadFailed")
    assert failed["Parameters"]["reason"] == "lambda_error"
    assert {"site_code.$", "doc_id.$", "source.$"} <= set(failed["Parameters"])


def test_discover_failure_keeps_other_sources() -> None:
    discover = _state("Discover")
    assert discover["ItemsPath"] == "$.sources"
    assert discover["MaxConcurrency"] == 8
    failed = _state("Discover", "DiscoverFailed")
    assert failed["Parameters"] == {"source.$": "$.source", "status": "FAILED", "items": []}
    out = _state("Download", "SourceResults")["Parameters"]
    assert out == {"source.$": "$.source", "status.$": "$.status", "results.$": "$.results"}


def test_finalize_input_matches_the_handler() -> None:
    import inspect

    from ingest.collect.handlers import finalize

    params = _state("Finalize")["Parameters"]
    source = inspect.getsource(finalize.run)
    for key in params:
        assert '"' + key.removesuffix(".$") + '"' in source


def test_should_ingest_and_start_ingest() -> None:
    choice = _state("ShouldIngest")
    assert choice["Choices"][0] == {
        "Variable": "$.finalize.result_code",
        "StringEquals": "COLLECT_FAILED",
        "Next": "CollectFailed",
    }
    rule = choice["Choices"][1]["And"]
    assert {"Variable": "$.finalize.n_items", "NumericGreaterThan": 0} in rule
    assert {"Variable": "$.start_ingest", "BooleanEquals": True} in rule
    start = _state("StartIngest")
    assert start["Resource"] == "arn:aws:states:::states:startExecution.sync:2"
    assert start["Parameters"]["Name.$"] == "$.finalize.ingest_run_id"
    assert start["Parameters"]["Input"]["manifest_key.$"] == "$.finalize.manifest_key"
    assert _state("Targets")["Catch"][0]["Next"] == "CollectFailed"
    assert _state("CollectFailed")["Error"] == "COLLECT_FAILED"


def _rule(rule: dict[str, Any], data: dict[str, Any]) -> bool:
    """The subset of Choice rules collect.asl.json uses (And · Or · StringEquals · IsPresent)."""
    if "And" in rule:
        return all(_rule(r, data) for r in rule["And"])
    if "Or" in rule:
        return any(_rule(r, data) for r in rule["Or"])
    key = rule["Variable"].removeprefix("$.")
    if "IsPresent" in rule:
        return (key in data) == rule["IsPresent"]
    return data.get(key) == rule["StringEquals"]


def _after_download(result: dict[str, Any]) -> str:
    choice = _state("Download", "SourceQueue", "NeedsReason")
    for c in choice["Choices"]:
        if _rule(c, result):
            return str(c["Next"])
    return str(choice["Default"])


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        ({"status": "NEW", "kind": "regulation"}, "ReasonSummary"),
        ({"status": "CHANGED", "kind": "version_of"}, "ReasonSummary"),
        ({"status": "UNCHANGED", "kind": "regulation"}, "Downloaded"),
        ({"status": "NEW", "kind": "list_page"}, "Downloaded"),
        ({"status": "BLOCKED", "kind": "regulation"}, "Downloaded"),
        ({"status": "NEW"}, "Downloaded"),
    ],
)
def test_reason_step_only_for_new_versions(result: dict[str, Any], expected: str) -> None:
    # Q01 (06-collect-dates.md 14.5): after the date step, NEW / CHANGED versions only
    assert _state("Download", "SourceQueue", "DownloadDocument")["Next"] == "NeedsReason"
    assert _after_download(result) == expected


def test_reason_failure_passes_the_download_result_on() -> None:
    task = _state("Download", "SourceQueue", "ReasonSummary")
    assert task["Resource"] == "${ReasonFunctionArn}"
    assert task["End"] is True
    assert task["Catch"][0]["ResultPath"] == "$.reason_error"  # input (the result) is kept
    failed = _state("Download", "SourceQueue", "ReasonFailed")
    assert failed["ResultPath"] == "$.reason_outcome"
    assert "Parameters" not in failed

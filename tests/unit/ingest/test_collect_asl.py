"""Static checks of ingest/sfn/collect.asl.json (06-collect-dates.md 5.2 · 14.1): no AWS call."""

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
    "CollectStateMachineArn",
    "DataBucket",
    "OpsTopicArn",
    "BrowserFunctionArn",
    "HarnessArn",
}


def _body(state: dict[str, Any]) -> dict[str, Any] | None:
    """The inner machine of an inline (`Iterator`) or Distributed (`ItemProcessor`) Map."""
    return state.get("Iterator") or state.get("ItemProcessor")


def _scopes(machine: dict[str, Any]) -> Iterator[dict[str, Any]]:
    yield machine
    for state in machine["States"].values():
        if _body(state):
            yield from _scopes(_body(state))  # type: ignore[arg-type]


def _next(state: dict[str, Any]) -> list[str]:
    out = [state["Next"]] if "Next" in state else []
    out += [c["Next"] for c in state.get("Catch", [])]
    out += [c["Next"] for c in state.get("Choices", [])]
    out += [state["Default"]] if "Default" in state else []
    return out


def _state(*path: str) -> dict[str, Any]:
    machine = ASL
    for name in path[:-1]:
        machine = _body(machine["States"][name])  # type: ignore[assignment]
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
    names = list(ASL["States"])
    order = ["Targets", "Download", "Finalize", "ShouldIngest", "StartIngest"]
    assert [n for n in names if n in order] == order
    # Q04 (14.1): Discover runs inside the Download child execution, one per source
    assert "Discover" not in names
    assert _body(ASL["States"]["Download"])["StartAt"] == "DiscoverSource"  # type: ignore[index]
    assert ASL["TimeoutSeconds"] > 0


def test_download_is_a_distributed_map_over_sources() -> None:
    from rqa_common.config import thresholds

    dl = _state("Download")
    assert dl["Type"] == "Map"
    assert dl["ItemProcessor"]["ProcessorConfig"] == {
        "Mode": "DISTRIBUTED",
        "ExecutionType": "STANDARD",  # FDA 60 s spacing: a child runs longer than 5 minutes
    }
    reader = dl["ItemReader"]
    assert reader["Resource"] == "arn:aws:states:::s3:getObject"
    assert reader["ReaderConfig"] == {"InputType": "JSON"}
    assert reader["Parameters"] == {"Bucket": "${DataBucket}", "Key.$": "$.sources_key"}
    assert "ItemBatcher" not in dl  # one item = one source (14.1 fallback)
    assert dl["ToleratedFailurePercentage"] == thresholds().get_int("collect.tolerated_failure_pct")
    writer = dl["ResultWriter"]["Parameters"]
    assert writer["Bucket"] == "${DataBucket}"
    assert writer["Prefix.$"] == "States.Format('staging/crawl/run_id={}', $.run_id)"
    assert dl["ResultPath"] == "$.download"
    assert dl["Catch"][0]["Next"] == "AlertFailed"
    assert _state("Finalize")["Parameters"]["map_result.$"] == "$.download.ResultWriterDetails"


def test_scheduled_start_hands_off_under_the_day_name() -> None:
    choice = _state("IsHandoff")
    assert _state("Targets")["Next"] == "IsHandoff"
    assert choice["Choices"] == [{"Variable": "$.handoff", "IsPresent": True, "Next": "Handoff"}]
    assert choice["Default"] == "Download"
    task = _state("Handoff")
    assert task["Resource"] == "arn:aws:states:::aws-sdk:sfn:startExecution"
    assert task["Parameters"] == {
        "StateMachineArn": "${CollectStateMachineArn}",
        "Name.$": "$.handoff.run_id",
        "Input.$": "$.handoff.input",
    }
    catches = {c["ErrorEquals"][0]: c["Next"] for c in task["Catch"]}
    assert catches == {
        "Sfn.ExecutionAlreadyExistsException": "AlreadyStarted",  # not twice a day
        "States.ALL": "AlertFailed",
    }
    assert _state("AlreadyStarted")["Type"] == "Succeed"


@pytest.mark.parametrize("name", ["AlertFailed", "AlertPartial"])
def test_ops_alert_is_skipped_when_the_topic_is_missing(name: str) -> None:
    task = _state(name)
    assert task["Resource"] == "arn:aws:states:::sns:publish"
    assert task["Parameters"]["TopicArn"] == "${OpsTopicArn}"
    assert task["ResultPath"] is None
    assert task["Catch"] == [
        {"ErrorEquals": ["States.ALL"], "ResultPath": None, "Next": task["Next"]}
    ]


def test_every_failure_goes_through_the_alert() -> None:
    for name, state in ASL["States"].items():
        for target in _next(state):
            if target == "CollectFailed":
                assert name == "AlertFailed", name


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
    assert wait == {"Type": "Wait", "SecondsPath": "$.wait_s", "Next": "NeedsBrowser"}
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
    assert _state("Download", "DiscoverSource")["Next"] == "SourceQueue"
    failed = _state("Download", "DiscoverFailed")
    assert failed["Parameters"] == {"source.$": "$.source", "status": "FAILED", "items": []}
    assert failed["End"] is True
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
        "Next": "AlertFailed",
    }
    assert choice["Choices"][1] == {
        "Variable": "$.finalize.counts.partial",
        "BooleanEquals": True,
        "Next": "AlertPartial",
    }
    assert _state("AlertPartial")["Next"] == "ShouldStartIngest"
    assert _state("ShouldStartIngest")["Choices"][0]["And"] == choice["Choices"][2]["And"]
    rule = choice["Choices"][2]["And"]
    assert {"Variable": "$.finalize.n_items", "NumericGreaterThan": 0} in rule
    assert {"Variable": "$.start_ingest", "BooleanEquals": True} in rule
    start = _state("StartIngest")
    assert start["Resource"] == "arn:aws:states:::states:startExecution.sync:2"
    assert start["Parameters"]["Name.$"] == "$.finalize.ingest_run_id"
    assert start["Parameters"]["Input"]["manifest_key.$"] == "$.finalize.manifest_key"
    assert _state("Targets")["Catch"][0]["Next"] == "AlertFailed"
    assert _state("CollectFailed")["Error"] == "COLLECT_FAILED"


def _rule(rule: dict[str, Any], data: dict[str, Any]) -> bool:
    """The subset of Choice rules collect.asl.json uses (And · Or · Not · StringEquals ·
    BooleanEquals · IsPresent · IsNull)."""
    if "And" in rule:
        return all(_rule(r, data) for r in rule["And"])
    if "Or" in rule:
        return any(_rule(r, data) for r in rule["Or"])
    if "Not" in rule:
        return not _rule(rule["Not"], data)
    key = rule["Variable"].removeprefix("$.")
    if "IsPresent" in rule:
        return (key in data) == rule["IsPresent"]
    if "IsNull" in rule:
        return key in data and (data[key] is None) == rule["IsNull"]
    if "BooleanEquals" in rule:
        return data.get(key) is rule["BooleanEquals"]
    return data.get(key) == rule["StringEquals"]


def _choose(name: str, data: dict[str, Any]) -> str:
    choice = _state("Download", "SourceQueue", name)
    for c in choice["Choices"]:
        if _rule(c, data):
            return str(c["Next"])
    return str(choice["Default"])


def _after_download(result: dict[str, Any]) -> str:
    return _choose("NeedsReason", result)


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
    assert _state("Download", "SourceQueue", "DownloadDocument")["Next"] == "NeedsRender"
    assert _choose("NeedsRender", result) == "NeedsAssist"
    assert _choose("NeedsAssist", result) == "NeedsReason"
    assert _after_download(result) == expected


def test_reason_failure_passes_the_download_result_on() -> None:
    task = _state("Download", "SourceQueue", "ReasonSummary")
    assert task["Resource"] == "${ReasonFunctionArn}"
    assert task["End"] is True
    assert task["Catch"][0]["ResultPath"] == "$.reason_error"  # input (the result) is kept
    failed = _state("Download", "SourceQueue", "ReasonFailed")
    assert failed["ResultPath"] == "$.reason_outcome"
    assert "Parameters" not in failed


@pytest.mark.parametrize(
    ("item", "expected"),
    [
        ({"fetch_route": "browser", "skip": None}, "RenderPage"),
        ({"fetch_route": "browser"}, "RenderPage"),
        ({"fetch_route": "browser", "skip": "robots_disallow"}, "DownloadDocument"),
        ({"fetch_route": "browser", "skip": "manual_required"}, "DownloadDocument"),
        ({"fetch_route": "http", "skip": None}, "DownloadDocument"),
        ({"skip": None}, "DownloadDocument"),
    ],
)
def test_browser_rows_are_rendered_before_download(item: dict[str, Any], expected: str) -> None:
    # Q03 (06-collect-dates.md 14.3)
    assert _choose("NeedsBrowser", item) == expected


def test_render_task_writes_rendered_and_falls_through_to_download() -> None:
    task = _state("Download", "SourceQueue", "RenderPage")
    assert task["Resource"] == "${BrowserFunctionArn}"
    assert task["ResultPath"] == "$.rendered"  # the item is kept for download
    assert task["Next"] == "DownloadDocument"
    assert task["Catch"][0] == {
        "ErrorEquals": ["States.ALL"],
        "ResultPath": "$.rendered_error",
        "Next": "DownloadDocument",
    }
    assert task["TimeoutSeconds"] > 120  # the browser Lambda's own timeout (CDK)


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        ({"render_again": True, "url": "u"}, "RenderPage"),
        ({"render_again": True, "rendered": {}}, "NeedsAssist"),  # rendered once already
        ({"render_again": True, "rendered_error": {}}, "NeedsAssist"),
        ({"render_again": False}, "NeedsAssist"),
        ({"status": "NEW", "kind": "regulation"}, "NeedsAssist"),
    ],
)
def test_short_http_body_is_rendered_once(result: dict[str, Any], expected: str) -> None:
    assert _choose("NeedsRender", result) == expected


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        ({"assist": {"reason": "link_not_found", "prompt": "{}"}}, "AskHarness"),
        ({"assist": {}, "harness": {}}, "NeedsReason"),  # asked once already
        ({"assist": {}, "harness_error": {}}, "NeedsReason"),
        ({"status": "NOT_FOUND", "reason": "link_not_found"}, "NeedsReason"),  # feature off
        ({"status": "NEW", "kind": "regulation"}, "NeedsReason"),
    ],
)
def test_rule_failure_is_asked_to_the_harness_once(result: dict[str, Any], expected: str) -> None:
    # Q05 (06-collect-dates.md 14.4)
    assert _choose("NeedsRender", result) == "NeedsAssist"
    assert _choose("NeedsAssist", result) == expected


def test_harness_task_is_request_response_and_falls_through_to_download() -> None:
    task = _state("Download", "SourceQueue", "AskHarness")
    assert task["Resource"] == "arn:aws:states:::bedrockagentcore:invokeHarness"  # no .sync
    params = task["Parameters"]
    assert params["HarnessArn"] == "${HarnessArn}"
    assert params["RuntimeSessionId.$"] == "States.UUID()"
    assert params["Messages"] == [{"Role": "user", "Content": [{"Text.$": "$.assist.prompt"}]}]
    assert set(params) == {"HarnessArn", "RuntimeSessionId.$", "Messages"}  # no model override
    assert task["TimeoutSeconds"] <= 900  # the invokeHarness Task limit (15 minutes)
    assert task["ResultPath"] == "$.harness"  # the item is kept for download
    assert task["Next"] == "DownloadDocument"
    assert task["Catch"] == [
        {"ErrorEquals": ["States.ALL"], "ResultPath": "$.harness_error", "Next": "DownloadDocument"}
    ]
    assert task["Retry"][0]["ErrorEquals"] == ["BedrockAgentCore.ThrottlingException"]


def test_assist_request_is_what_download_returns() -> None:
    import inspect

    from ingest.collect import pipeline

    source = inspect.getsource(pipeline.assist_request)
    assert '"assist"' in source
    assert '"prompt"' in source
    fetch = inspect.getsource(pipeline.fetch_harness)
    assert 'item.get("harness")' in fetch
    assert 'item.get("harness_error")' in fetch

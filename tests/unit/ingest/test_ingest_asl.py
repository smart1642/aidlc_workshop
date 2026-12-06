"""Static checks of ingest/sfn/ingest.asl.json (07-parse-ingest-kb.md 8.2): no AWS call."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any

import pytest

from tests.unit.helpers import REPO_ROOT

ASL_PATH = REPO_ROOT / "ingest/sfn/ingest.asl.json"
ASL: dict[str, Any] = json.loads(ASL_PATH.read_text(encoding="utf-8"))
SUBSTITUTIONS = {
    "ManifestFunctionArn",
    "ParseFunctionArn",
    "RegistryTableName",
    "DataBucketName",
    "CompareFunctionArn",
    "AboxJobName",
    "CuratedJobName",
    "KbId",
    "KbDataSourceId",
}
NO_CATCH = {"WriteRunMeta", "WriteLatestIngest"}  # 8.2: "—" (retries only)


def _inner(state: dict[str, Any]) -> dict[str, Any] | None:
    return state.get("ItemProcessor") or state.get("Iterator")


def _scopes(machine: dict[str, Any]) -> Iterator[dict[str, Any]]:
    yield machine
    for state in machine["States"].values():
        inner = _inner(state)
        if inner:
            yield from _scopes(inner)


def _all_states(machine: dict[str, Any] = ASL) -> Iterator[tuple[str, dict[str, Any]]]:
    for scope in _scopes(machine):
        yield from scope["States"].items()


def _next(state: dict[str, Any]) -> list[str]:
    out = [state["Next"]] if "Next" in state else []
    out += [c["Next"] for c in state.get("Catch", [])]
    out += [c["Next"] for c in state.get("Choices", [])]
    out += [state["Default"]] if "Default" in state else []
    return out


def _state(*path: str) -> dict[str, Any]:
    machine = ASL
    for name in path[:-1]:
        inner = _inner(machine["States"][name])
        assert inner is not None
        machine = inner
    return dict(machine["States"][path[-1]])


@pytest.mark.parametrize("scope", list(_scopes(ASL)), ids=lambda s: s["StartAt"])
def test_every_scope_is_closed_and_reachable(scope: dict[str, Any]) -> None:
    states = scope["States"]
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


def test_state_order_follows_the_design() -> None:
    names = list(ASL["States"])
    order = [
        "ValidateManifest",
        "CheckAccount",
        "AcquireLock",
        "MapA",
        "WriteMapAResults",
        "MapB",
        "AboxLoad",
        "CuratedBuild",
        "ReadSummary",
        "HasKbChanges",
        "StartIngestion",
        "WaitIngestion",
        "MarkIngested",
        "ReleaseLock",
        "WriteRunMeta",
    ]
    assert [n for n in names if n in order] == order


def test_substitutions_only_and_no_literals() -> None:
    text = ASL_PATH.read_text(encoding="utf-8")
    assert set(re.findall(r"\$\{(\w+)\}", text)) == SUBSTITUTIONS
    assert not re.search(r"\d{12}", text)
    assert "arn:aws:lambda" not in text


def test_every_task_has_a_timeout_and_a_catch() -> None:
    for name, state in _all_states():
        if state["Type"] != "Task":
            continue
        assert 0 < state["TimeoutSeconds"] <= 3600, name
        if name not in NO_CATCH:
            assert state.get("Catch"), name + " has no Catch"
    assert ASL["TimeoutSeconds"] == 12600
    # SDK steps + Map A + Map B (one Lambda wave) + abox-load + curated-build + KB wait + rest
    budget = 60 * 8 + 900 + 900 + 2700 + 900 + 30 * 120 + 600
    budget += 30 * 40 + 900  # one scan document: Textract wait + second Parse (Q06)
    assert budget < ASL["TimeoutSeconds"]


def test_run_ids_come_from_the_execution_name() -> None:
    validate = _state("ValidateManifest")
    assert validate["Parameters"] == {
        "manifest_key.$": "$.manifest_key",
        "ingest_run_id.$": "$$.Execution.Name",
    }
    for name, job in (("AboxLoad", "${AboxJobName}"), ("CuratedBuild", "${CuratedJobName}")):
        load = _state(name)
        assert load["Resource"] == "arn:aws:states:::glue:startJobRun.sync"
        assert load["Parameters"]["JobName"] == job
        assert load["Parameters"]["Arguments"] == {
            "--run_id.$": "$$.Execution.Name",
            "--manifest_key.$": "$.manifest.manifest_key",
        }
    write = _state("WriteMapAResults")["Parameters"]
    assert write["Key.$"].startswith("States.Format('staging/parse/run_id={}/results.json'")
    assert write["Body.$"] == "States.JsonToString($.mapA)"


def test_account_check_and_lock() -> None:
    assert _state("HasTargetAccount")["Choices"][0]["StringEquals"] == ""
    match = _state("AccountMatches")["Choices"][0]
    assert match["StringEqualsPath"] == "$.manifest.target_account"
    assert _state("AccountMismatch")["Next"] == "ReleaseLockOnError"
    lock = _state("AcquireLock")
    params = lock["Parameters"]
    assert params["Item"]["PK"] == {"S": "LOCK#INGEST"}
    assert params["ConditionExpression"] == "attribute_not_exists(PK) OR expires_at < :now"
    assert "lock_expires_epoch" in params["Item"]["expires_at"]["N.$"]
    assert lock["Catch"][0] == {
        "ErrorEquals": ["DynamoDB.ConditionalCheckFailedException"],
        "ResultPath": "$.error",
        "Next": "WriteRunMetaLocked",
    }
    # Q18 (04 3, D-095): the refused run records LOCKED without touching the lock or another run
    locked = _state("WriteRunMetaLocked")
    item = locked["Parameters"]["Item"]
    assert item["PK"] == {"S.$": "States.Format('RUN#{}', $$.Execution.Name)"}
    assert item["result_code"] == {"S": "LOCKED"}
    assert "LOCK#INGEST" not in json.dumps(locked)
    assert locked["Parameters"]["ConditionExpression"] == "attribute_not_exists(PK)"
    assert locked["Next"] == "Locked"
    assert locked["Catch"][0]["Next"] == "Locked"  # a failed record still ends in LOCKED
    assert _state("Locked") == {
        "Type": "Fail",
        "Error": "LOCKED",
        "Cause": "another ingest run holds LOCK#INGEST",
    }
    for name in ("ReleaseLock", "ReleaseLockOnError"):
        assert _state(name)["Parameters"]["ConditionExpression"] == "run_id = :me"


def test_map_a_feeds_the_parse_handler_and_marks_failures() -> None:
    import inspect

    from ingest.parse import handler

    map_a = _state("MapA")
    assert map_a["ItemsPath"] == "$.manifest.groups"
    queue = _state("MapA", "DocQueue")
    assert queue["MaxConcurrency"] == 1  # the same doc_id in order
    source = inspect.getsource(handler)  # run() and ocr_step() read the event
    for key in queue["ItemSelector"]:
        assert 'event["' + key.removesuffix(".$") + '"]' in source or (
            'event.get("' + key.removesuffix(".$") + '"' in source
        )
    choice = _state("MapA", "DocQueue", "ParseFailed")
    assert choice["Choices"][0]["Next"] == "MarkFailed"
    on_error = _state("MapA", "DocQueue", "MarkFailedOnError")["Parameters"]
    assert on_error["Key"]["SK"]["S.$"].startswith("States.Format('VER#{}#{}'")
    assert on_error["ExpressionAttributeValues"] == {":failed": {"S": "FAILED"}}
    failed = _state("MapA", "DocQueue", "FailedSummary")["Parameters"]
    assert failed["status"] == "failed"
    assert {"doc_id.$", "file_sha.$"} <= set(failed)


def test_map_b_feeds_the_compare_handler_then_the_two_glue_jobs() -> None:
    """Q08 (07 16): Map B per document -> abox-load -> curated-build -> summary.json."""
    import inspect

    from ingest.compare import handler

    map_b = _state("MapB")
    assert map_b["ItemsPath"] == "$.manifest.groups"
    assert map_b["ResultPath"] is None  # the Lambda writes staging/change itself
    assert map_b["Next"] == "AboxLoad"
    assert map_b["Catch"][0]["Next"] == "ReleaseLockOnError"
    source = inspect.getsource(handler.run)
    for key in map_b["ItemSelector"]:
        assert 'event.get("' + key.removesuffix(".$") + '"' in source
    compare = _state("MapB", "Compare")
    assert compare["Resource"] == "${CompareFunctionArn}"
    assert compare["Retry"][0]["MaxAttempts"] == 2  # 07 16: "2회"
    assert compare["Catch"][0]["Next"] == "CompareFailed"
    assert _state("MapB", "CompareFailed")["Parameters"]["status"] == "failed"
    assert _state("AboxLoad")["Next"] == "CuratedBuild"
    assert _state("CuratedBuild")["Next"] == "ReadSummary"
    assert _state("CuratedBuild")["ResultPath"] == "$.load"
    assert "Load" not in ASL["States"]


def test_summary_fields_used_by_the_machine_exist() -> None:
    from glue import load as L

    summary = L.empty_summary()
    text = ASL_PATH.read_text(encoding="utf-8")
    for field in re.findall(r"\$\.load_summary\.summary\.(\w+)", text):
        assert field in summary, field
    assert _state("HasKbChanges")["Choices"][0]["Variable"] == "$.load_summary.summary.kb_changed"
    mark = _state("MarkIngested")
    assert mark["ItemsPath"] == "$.load_summary.summary.loaded"
    assert mark["MaxConcurrency"] == 10
    assert _state("MarkIngested", "MarkVersion")["Parameters"]["UpdateExpression"] == (
        "SET ingested_at = :t"
    )


def test_kb_ingestion_wait_and_outputs() -> None:
    start = _state("StartIngestion")
    assert start["Retry"][0]["ErrorEquals"] == ["BedrockAgent.ConflictException"]
    assert (start["Retry"][0]["IntervalSeconds"], start["Retry"][0]["MaxAttempts"]) == (60, 3)
    assert _state("WaitIngestion")["Seconds"] == 30
    done = _state("IngestionDone")["Choices"]
    assert done[0] == {
        "Variable": "$.ingestion_job.status",
        "StringEquals": "COMPLETE",
        "Next": "KbStats",
    }
    assert done[2]["NumericGreaterThanEquals"] == 119  # 120 checks in all
    assert set(_state("KbStats")["Parameters"]) == {
        "ingestion_job_id.$",
        "scanned.$",
        "indexed_new.$",
        "indexed_modified.$",
        "deleted.$",
        "failed.$",
    }
    out = _state("Done")["Parameters"]
    assert out["result_code"] == "OK"
    assert _state("LoadFailed")["Error"] == "LOAD_FAILED"


def test_run_meta_items() -> None:
    meta = _state("WriteRunMeta")["Parameters"]["Item"]
    assert meta["SK"] == {"S": "META"}
    assert set(meta["counts"]["M"]) == {
        "items",
        "loaded",
        "held",
        "failed",
        "clauses",
        "nodes",
        "edges",
        "kb_files",
        "review",
    }
    latest = _state("WriteLatestIngest")["Parameters"]["Item"]
    assert latest["SK"] == {"S": "LATEST_INGEST"}
    assert set(latest) == {"PK", "SK", "run_id", "started_at", "manifest_run_id"}
    failed = _state("WriteRunMetaFailed")["Parameters"]["Item"]
    assert failed["result_code"] == {"S": "LOAD_FAILED"}


def test_ocr_branch_runs_textract_and_parses_again() -> None:
    """Q06 (07 14, D-124 / D-125): needs_ocr -> Textract on scan.pdf -> Parse with the job id."""
    import inspect

    from ingest.parse import handler

    queue = _state("MapA", "DocQueue")
    assert queue["ItemSelector"]["ocr"] is True
    choices = _state("MapA", "DocQueue", "ParseFailed")["Choices"]
    assert choices[-1] == {"Variable": "$.status", "StringEquals": "needs_ocr", "Next": "StartOcr"}
    start = _state("MapA", "DocQueue", "StartOcr")
    assert start["Resource"] == "arn:aws:states:::aws-sdk:textract:startDocumentAnalysis"
    params = start["Parameters"]
    assert params["FeatureTypes"] == ["LAYOUT", "TABLES"]
    assert params["DocumentLocation"]["S3Object"]["Name.$"] == "$.ocr.input_key"
    assert params["OutputConfig"]["S3Prefix.$"] == "$.ocr.output_prefix"
    source = inspect.getsource(handler)
    assert '"input_key"' in source
    assert '"output_prefix"' in source
    for name in ("StartOcr", "OcrStatus"):
        throttle = _state("MapA", "DocQueue", name)["Retry"][0]
        assert "Textract.ProvisionedThroughputExceededException" in throttle["ErrorEquals"]
        assert throttle["JitterStrategy"] == "FULL"
        assert throttle["MaxDelaySeconds"] <= 300
    done = _state("MapA", "DocQueue", "OcrDone")
    nexts = {c.get("StringEquals", "limit"): c["Next"] for c in done["Choices"]}
    assert nexts == {
        "SUCCEEDED": "OcrParse",
        "FAILED": "OcrFailed",
        "PARTIAL_SUCCESS": "OcrFailed",
        "limit": "OcrFailed",
    }
    assert _state("MapA", "DocQueue", "OcrWait")["Seconds"] * 40 <= 1200
    again = _state("MapA", "DocQueue", "OcrParse")
    failed = _state("MapA", "DocQueue", "OcrFailed")
    assert again["Next"] == failed["Next"] == "Parse"
    assert again["Parameters"]["ocr_job_id.$"] == "$.ocr_job.job_id"
    assert failed["Parameters"]["ocr_failed"] is True
    for key in ("ocr_job_id", "ocr_failed"):
        assert 'event.get("' + key + '"' in source


def test_every_top_level_end_is_a_result_code() -> None:
    """Q18 (13 11): alarms and metrics read one value; each Fail of the machine is a result code."""
    from rqa_common.enums import ResultCode

    codes = {c.value for c in ResultCode}
    fails = {s["Error"] for s in ASL["States"].values() if s["Type"] == "Fail"}
    assert fails <= codes
    assert {"LOCKED", "LOAD_FAILED"} <= fails

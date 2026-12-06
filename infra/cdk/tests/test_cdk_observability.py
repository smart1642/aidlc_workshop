"""RqaObservability (Q18, 13-infra-security-ops.md 3.7 · 8.2): alarm invariants, SNS, dashboard."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from conftest import Synth

from rqa_cdk.stacks import observability as obs
from rqa_common.config import thresholds

STACK = "RqaObservability"


def _alarms(s: Synth) -> dict[str, dict[str, Any]]:
    return {
        v["Properties"]["AlarmName"]: v["Properties"]
        for v in s.resources(STACK, "AWS::CloudWatch::Alarm").values()
    }


def _topic_id(s: Synth) -> str:
    (topic_id,) = s.resources(STACK, "AWS::SNS::Topic")
    return topic_id


def test_seventh_stack_in_phase_2_only(dev: Synth, synth: Callable[..., Synth]) -> None:
    assert STACK in dev.stack_ids()
    assert len(dev.stack_ids()) == 7
    assert STACK not in synth(phase=1).stack_ids()
    assert STACK not in synth(layers="base,aurora,kb,agent,ingest,web").stack_ids()


def test_exactly_the_d103_alarms(dev: Synth) -> None:
    alarms = _alarms(dev)
    assert sorted(alarms) == [
        "rqa-alarm-collect-failed",
        "rqa-alarm-lambda-errors",
        "rqa-alarm-load-failed",
        "rqa-alarm-load-timed-out",
    ]
    # Freshness / discovery / AI-repeat alarms wait for the Scheduler (H-43, D-103).
    for props in alarms.values():
        assert props["Namespace"] in ("AWS/Lambda", "AWS/States")
        assert props["MetricName"] not in ("freshness_hours", "discovered", "ai_assisted")


def test_every_alarm_notifies_rqa_ops_and_ignores_missing_data(dev: Synth) -> None:
    topic = _topic_id(dev)
    period = thresholds()["ops.alarm.period_s"]
    for name, props in _alarms(dev).items():
        assert props["AlarmActions"] == [{"Ref": topic}], name
        assert props["TreatMissingData"] == "notBreaching", name
        assert props["Period"] == period, name
        assert props["Statistic"] == "Sum", name
        assert props["EvaluationPeriods"] == 1, name


def test_thresholds_come_from_the_yaml(dev: Synth) -> None:
    limits = thresholds()
    alarms = _alarms(dev)
    lam = alarms["rqa-alarm-lambda-errors"]
    assert lam["Threshold"] == limits["ops.alarm.lambda_errors"]
    assert lam["ComparisonOperator"] == "GreaterThanThreshold"
    assert "Dimensions" not in lam  # every function of the account
    collect = alarms["rqa-alarm-collect-failed"]
    assert collect["Threshold"] == limits["ops.alarm.collect_failed"]
    assert collect["ComparisonOperator"] == "GreaterThanOrEqualToThreshold"
    load = alarms["rqa-alarm-load-failed"]
    assert load["Threshold"] == limits["ops.alarm.load_failed"]
    assert load["MetricName"] == "ExecutionsFailed"
    assert alarms["rqa-alarm-load-timed-out"]["MetricName"] == "ExecutionsTimedOut"


def test_state_machines_by_naming_rule_arn(dev: Synth) -> None:
    alarms = _alarms(dev)
    text = json.dumps(alarms["rqa-alarm-collect-failed"]["Dimensions"])
    assert "stateMachine:rqa-collect" in text
    for name in ("rqa-alarm-load-failed", "rqa-alarm-load-timed-out"):
        assert "stateMachine:rqa-ingest" in json.dumps(alarms[name]["Dimensions"])
    # no cross-stack reference: nothing imported from another stack's outputs
    assert "Fn::ImportValue" not in json.dumps(dev.raw(STACK))


def test_topic_tls_only_and_no_subscription_without_email(
    dev: Synth, synth: Callable[..., Synth]
) -> None:
    (topic,) = dev.resources(STACK, "AWS::SNS::Topic").values()
    assert topic["Properties"]["TopicName"] == "rqa-ops"
    (policy,) = dev.resources(STACK, "AWS::SNS::TopicPolicy").values()
    assert "aws:SecureTransport" in json.dumps(policy)
    assert dev.resources(STACK, "AWS::SNS::Subscription") == {}
    s = synth(alarm_email="ops@example.com")
    (sub,) = s.resources(STACK, "AWS::SNS::Subscription").values()
    assert sub["Properties"]["Protocol"] == "email"
    assert sub["Properties"]["Endpoint"] == "ops@example.com"


def test_dashboard_reads_the_emf_names(dev: Synth) -> None:
    (board,) = dev.resources(STACK, "AWS::CloudWatch::Dashboard").values()
    assert board["Properties"]["DashboardName"] == "rqa-ops"
    body = json.dumps(board["Properties"]["DashboardBody"])
    for name in (*obs.COLLECT_METRICS, *obs.AGENT_METRICS, "cannot_answer", "latency_ms"):
        assert name in body, name
    assert "RQA" in body


def test_export_prefix_expires(dev: Synth, synth: Callable[..., Synth]) -> None:
    def rule(s: Synth) -> dict[str, Any]:
        (bucket,) = s.resources("RqaData", "AWS::S3::Bucket").values()
        rules = bucket["Properties"]["LifecycleConfiguration"]["Rules"]
        (found,) = [r for r in rules if r["Id"] == "export"]
        return dict(found)

    assert rule(dev)["Prefix"] == "export/"
    assert rule(dev)["ExpirationInDays"] == 30
    assert rule(synth(s3_export_expire_days=7))["ExpirationInDays"] == 7


def test_state_machines_log_and_trace(dev: Synth) -> None:
    machines = dev.resources("RqaIngest", "AWS::StepFunctions::StateMachine")
    groups = {
        k: v["Properties"]["LogGroupName"]
        for k, v in dev.resources("RqaIngest", "AWS::Logs::LogGroup").items()
    }
    found = {}
    for props in (m["Properties"] for m in machines.values()):
        cfg = props["LoggingConfiguration"]
        assert cfg["Level"] == "ALL"
        assert cfg["IncludeExecutionData"] is False  # inputs can hold source text
        assert props["TracingConfiguration"] == {"Enabled": True}
        (dest,) = cfg["Destinations"]
        ref = dest["CloudWatchLogsLogGroup"]["LogGroupArn"]["Fn::GetAtt"][0]
        found[props["StateMachineName"]] = groups[ref]
    assert found == {
        "rqa-collect": "/aws/vendedlogs/states/rqa-collect",
        "rqa-ingest": "/aws/vendedlogs/states/rqa-ingest",
    }

"""RqaObservability, phase 2 Q18 (13-infra-security-ops.md 3.7 · 8.2, 06-collect-dates.md 14.6).

Operations SNS topic `rqa-ops` (TLS only; e-mail subscription only when context `alarm_email` is
given, never committed) -> 4 alarms -> one dashboard `rqa-ops`.

Alarms (D-103: Lambda Errors, state machine failures and Budgets only; Budgets live outside the
stack, H-19). Start values are `ops.alarm.*` of config/thresholds.yaml:

- `rqa-alarm-lambda-errors`: AWS/Lambda `Errors` of every function (no dimension) > `lambda_errors`
- `rqa-alarm-collect-failed`: AWS/States `ExecutionsFailed` of `rqa-collect` >= `collect_failed`
- `rqa-alarm-load-failed`: AWS/States `ExecutionsFailed` of `rqa-ingest` > `load_failed`
- `rqa-alarm-load-timed-out`: AWS/States `ExecutionsTimedOut` of `rqa-ingest` >= 1

The account holds rqa only (D-105: a separate AWS account), so the account-wide Lambda metric is
the "API · tool errors" alarm of 8.2 and keeps working when Q13 adds tool Lambdas. Freshness,
discovery drop and AI-repeat alarms come with the Scheduler (H-43), so none here.

Other stacks are referenced by naming-rule ARNs only (no stack outputs, 13 3.7 · 4). Missing data
is "not breaching": a quiet day (`make pause`) raises nothing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from aws_cdk import ArnFormat, Duration, Stack
from aws_cdk import aws_cloudwatch as cw
from aws_cdk import aws_cloudwatch_actions as cw_actions
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sns_subscriptions as subs
from constructs import Construct

from rqa_cdk import naming
from rqa_cdk.config import Ctx
from rqa_cdk.constructs.sfn_collect import INGEST_STATE_MACHINE, STATE_MACHINE
from rqa_cdk.models import REPO_ROOT
from rqa_cdk.nag import acknowledge
from rqa_common.config import Thresholds, thresholds

OPS_TOPIC = naming.name("ops")
DASHBOARD = naming.name("ops")
NAMESPACE = "RQA"  # rqa_common.logging EMF namespace (03-architecture.md 6.2)
# EMF metric names the dashboard reads (03 6.2). R12 · R16 build on these names.
COLLECT_METRICS = (
    "discovered",
    "new",
    "changed",
    "unchanged",
    "failed",
    "quarantined",
    "blocked",
    "ai_assisted",
)
AGENT_METRICS = (
    "requests",
    "tool_calls",
    "llm_calls",
    "tokens_in",
    "tokens_out",
    "rerank_fallback",
    "zero_result_calls",
)
AGENT_DIMENSION = {"service": "agent"}  # agent.log_fields.emit_metrics


@dataclass(frozen=True)
class AlarmSpec:
    """One alarm: name, metric, comparison and the threshold key (or a fixed value)."""

    name: str
    namespace: str
    metric: str
    dimensions: dict[str, str] | None
    comparison: cw.ComparisonOperator
    threshold: float
    description: str


def alarm_specs(limits: Thresholds, stack: Stack) -> list[AlarmSpec]:
    def machine(name: str) -> str:
        return stack.format_arn(
            service="states",
            resource="stateMachine",
            resource_name=name,
            arn_format=ArnFormat.COLON_RESOURCE_NAME,
        )

    gt = cw.ComparisonOperator.GREATER_THAN_THRESHOLD
    ge = cw.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD
    return [
        AlarmSpec(
            naming.name("alarm", "lambda-errors"),
            "AWS/Lambda",
            "Errors",
            None,
            gt,
            float(limits["ops.alarm.lambda_errors"]),
            "Lambda Errors of any rqa function (API, tools, collect, parse) - 13 8.2",
        ),
        AlarmSpec(
            naming.name("alarm", "collect-failed"),
            "AWS/States",
            "ExecutionsFailed",
            {"StateMachineArn": machine(STATE_MACHINE)},
            ge,
            float(limits["ops.alarm.collect_failed"]),
            "rqa-collect ended in COLLECT_FAILED (or another failure) - 06 14.6",
        ),
        AlarmSpec(
            naming.name("alarm", "load-failed"),
            "AWS/States",
            "ExecutionsFailed",
            {"StateMachineArn": machine(INGEST_STATE_MACHINE)},
            gt,
            float(limits["ops.alarm.load_failed"]),
            "rqa-ingest ended in LOAD_FAILED or LOCKED - 13 8.2 / 11",
        ),
        AlarmSpec(
            naming.name("alarm", "load-timed-out"),
            "AWS/States",
            "ExecutionsTimedOut",
            {"StateMachineArn": machine(INGEST_STATE_MACHINE)},
            ge,
            1.0,
            "rqa-ingest hit its TimeoutSeconds (the lock expires on its own) - 07 8",
        ),
    ]


class ObservabilityStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, *, ctx: Ctx, **kwargs: Any) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.ctx = ctx
        limits = thresholds({"RQA_BUNDLE_ROOT": str(REPO_ROOT)})
        self.period = Duration.seconds(int(limits["ops.alarm.period_s"]))
        self.topic = sns.Topic(self, "OpsTopic", topic_name=OPS_TOPIC, enforce_ssl=True)
        acknowledge(
            self.topic,
            "Alarm notices hold names and counts only; an AWS managed key cannot be used by "
            "CloudWatch alarms and a customer key here would need RqaData's key by output.",
            "AwsSolutions-SNS2",
        )
        if ctx.alarm_email:
            self.topic.add_subscription(subs.EmailSubscription(ctx.alarm_email))
        self.alarms: dict[str, cw.Alarm] = {}
        action = cw_actions.SnsAction(self.topic)
        for spec in alarm_specs(limits, self):
            alarm = cw.Alarm(
                self,
                "Alarm-" + spec.name,
                alarm_name=spec.name,
                alarm_description=spec.description,
                metric=cw.Metric(
                    namespace=spec.namespace,
                    metric_name=spec.metric,
                    dimensions_map=spec.dimensions,
                    statistic="Sum",
                    period=self.period,
                ),
                threshold=spec.threshold,
                comparison_operator=spec.comparison,
                evaluation_periods=1,
                datapoints_to_alarm=1,
                treat_missing_data=cw.TreatMissingData.NOT_BREACHING,
            )
            alarm.add_alarm_action(action)
            self.alarms[spec.name] = alarm
        self.dashboard = self._dashboard()

    def _search(self, query: str, label: str) -> cw.MathExpression:
        return cw.MathExpression(
            expression="SEARCH('" + query + "', 'Sum', " + str(self.period.to_seconds()) + ")",
            label=label,
            period=self.period,
        )

    def _metric(self, name: str) -> cw.Metric:
        return cw.Metric(
            namespace=NAMESPACE,
            metric_name=name,
            dimensions_map=AGENT_DIMENSION,
            statistic="Sum",
            period=self.period,
        )

    def _dashboard(self) -> cw.Dashboard:
        board = cw.Dashboard(self, "Dashboard", dashboard_name=DASHBOARD)
        board.add_widgets(
            cw.AlarmStatusWidget(
                title="Alarms", alarms=list(self.alarms.values()), width=24, height=3
            )
        )
        board.add_widgets(
            cw.GraphWidget(
                title="Lambda errors (rqa-*)",
                left=[
                    self._search(
                        '{AWS/Lambda,FunctionName} MetricName="Errors" rqa-', "Errors"
                    )
                ],
                width=12,
            ),
            cw.GraphWidget(
                title="State machines: failed / timed out / succeeded",
                left=[
                    self._search(
                        "{AWS/States,StateMachineArn} rqa- "
                        'MetricName=("ExecutionsFailed" OR "ExecutionsTimedOut" '
                        'OR "ExecutionsSucceeded")',
                        "Executions",
                    )
                ],
                width=12,
            ),
        )
        board.add_widgets(
            cw.GraphWidget(
                title="Collect per source (EMF, CL-16)",
                left=[
                    self._search(
                        "{" + NAMESPACE + ',source} MetricName="' + m + '"', m
                    )
                    for m in COLLECT_METRICS
                ],
                width=12,
            ),
            cw.GraphWidget(
                title="Agent requests and calls (EMF, AG-17)",
                left=[self._metric(m) for m in AGENT_METRICS],
                width=12,
            ),
        )
        board.add_widgets(
            cw.GraphWidget(
                title="cannot_answer by reason (EMF)",
                left=[
                    self._search(
                        "{" + NAMESPACE + ',reason} MetricName="cannot_answer"', "cannot_answer"
                    )
                ],
                width=8,
            ),
            cw.GraphWidget(
                title="Agent latency ms p50 / p95 (EMF)",
                left=[
                    cw.Metric(
                        namespace=NAMESPACE,
                        metric_name="latency_ms",
                        dimensions_map=AGENT_DIMENSION,
                        statistic=stat,
                        period=self.period,
                        label=stat,
                    )
                    for stat in ("p50", "p95")
                ],
                width=8,
            ),
            cw.GraphWidget(
                title="Bedrock throttles (dashboard only, D-103)",
                left=[
                    self._search(
                        '{AWS/Bedrock,ModelId} MetricName="InvocationThrottles"', "Throttles"
                    )
                ],
                width=8,
            ),
        )
        return board

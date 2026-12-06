"""State machine `rqa-collect` from ingest/sfn/collect.asl.json (13-infra-security-ops.md 3.5).

The ASL file is the source of truth; this construct only fills its `${...}` substitutions with
the Lambda, `rqa-ingest` and `rqa-collect` (itself, Q04 scheduled hand-off) ARNs, the data bucket
(Download Distributed Map ItemReader / ResultWriter), the operations topic `rqa-ops` (by name:
RqaObservability is deployed later, a missing topic makes the publish fail and be skipped, 13
3 rule 5) and the Harness ARN (Q05), and sets the Download Map's MaxConcurrency from context
`map_concurrency` (06-collect-dates.md 5.2 · 14.1).

Q04 (06 14.1, 13 3.5): EventBridge Scheduler `rqa-collect-daily` (feature `scheduler`), always
synthesized DISABLED; people turn it on with `make resume SCHEDULER=on` after the cost is
measured (H-43). Role `rqa-scheduler` may only start `rqa-collect`.

The per-document states live in the Download child (`ItemProcessor` -> `SourceQueue.Iterator`)
and are found by name (`item_states`). Without feature `playwright` the browser states
(`NeedsBrowser` · `RenderPage` · `NeedsRender`, Q03 14.3) are cut out, so browser rows reach
download unrendered and stay BLOCKED(manual_required) as in the 1st phase. Without a Harness ARN
(feature `harness` off, Q05 14.4) the states `NeedsAssist` · `AskHarness` are cut out too, so a
rule failure stays the result (download is not told to ask either: no RQA_COLLECT_HARNESS).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from aws_cdk import ArnFormat, Stack
from aws_cdk import aws_iam as iam
from aws_cdk import aws_scheduler as scheduler
from aws_cdk import aws_stepfunctions as sfn
from constructs import Construct

from rqa_cdk import naming
from rqa_cdk.constructs import roles

REPO_ROOT = Path(__file__).resolve().parents[4]
ASL_FILE = REPO_ROOT / "ingest" / "sfn" / "collect.asl.json"
STATE_MACHINE = naming.name("collect")
INGEST_STATE_MACHINE = naming.name("ingest")
SCHEDULE = naming.name("collect", "daily")
# 06 14.1: once before dawn, Asia/Seoul. A start value; people may change it when they turn the
# schedule on (H-43).
SCHEDULE_EXPRESSION = "cron(0 3 * * ? *)"
SCHEDULE_TIMEZONE = "Asia/Seoul"
SCHEDULE_RETRIES = 2
FUNCTION_KEYS = {
    "targets": "TargetsFunctionArn",
    "discover": "DiscoverFunctionArn",
    "download": "DownloadFunctionArn",
    "finalize": "FinalizeFunctionArn",
    "reason": "ReasonFunctionArn",
    "browser": "BrowserFunctionArn",
}
HARNESS_KEY = "HarnessArn"
BROWSER_STATES = ("NeedsBrowser", "RenderPage", "NeedsRender")
HARNESS_STATES = ("NeedsAssist", "AskHarness")


def item_states(asl: Mapping[str, Any]) -> dict[str, Any]:
    """The states of the per-document loop (the scope that holds `DownloadDocument`), found by
    name so a change of the Map around it (Q04 Distributed Map) does not move this code."""
    states: dict[str, Any] = asl.get("States") or {}
    if "DownloadDocument" in states:
        return states
    for state in states.values():
        for key in ("Iterator", "ItemProcessor"):
            if isinstance(state.get(key), dict):
                found = item_states(state[key])
                if found:
                    return found
    return {}


def _redirect(states: dict[str, Any], old: str, new: str) -> None:
    """Every Next / Default / Choice / Catch that names `old` names `new` instead."""
    for state in states.values():
        if state.get("Next") == old:
            state["Next"] = new
        if state.get("Default") == old:
            state["Default"] = new
        for rule in [*state.get("Choices", []), *state.get("Catch", [])]:
            if rule.get("Next") == old:
                rule["Next"] = new


def definition(
    map_concurrency: int, path: Path = ASL_FILE, *, browser: bool = True, harness: bool = True
) -> str:
    """The ASL text with Download.MaxConcurrency = map_concurrency, without the browser states
    when `browser` is False and without the Harness states when `harness` is False."""
    asl: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    asl["States"]["Download"]["MaxConcurrency"] = map_concurrency
    states = item_states(asl)
    if not harness:
        for name in HARNESS_STATES:
            states.pop(name)
        _redirect(states, "NeedsAssist", "NeedsReason")
    if not browser:
        after = states["NeedsRender"]["Default"]
        for name in BROWSER_STATES:
            states.pop(name)
        states["Spacing"]["Next"] = "DownloadDocument"
        states["DownloadDocument"]["Next"] = after
    return json.dumps(asl, ensure_ascii=False, separators=(",", ":"))


def state_machine_arn(stack: Stack, name: str) -> str:
    return stack.format_arn(
        service="states",
        resource="stateMachine",
        resource_name=name,
        arn_format=ArnFormat.COLON_RESOURCE_NAME,
    )


class CollectStateMachine(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        function_arns: Mapping[str, str],
        role: iam.IRole,
        map_concurrency: int,
        bucket_name: str,
        harness_arn: str | None = None,
    ) -> None:
        super().__init__(scope, construct_id)
        stack = Stack.of(self)
        subs = {FUNCTION_KEYS[k]: arn for k, arn in function_arns.items()}
        browser = "browser" in function_arns
        subs["IngestStateMachineArn"] = state_machine_arn(stack, INGEST_STATE_MACHINE)
        subs["CollectStateMachineArn"] = state_machine_arn(stack, STATE_MACHINE)
        subs["DataBucket"] = bucket_name
        subs["OpsTopicArn"] = roles.ops_topic_arn(stack)
        if harness_arn:
            subs[HARNESS_KEY] = harness_arn
        self.state_machine = sfn.StateMachine(
            self,
            "StateMachine",
            state_machine_name=STATE_MACHINE,
            definition_body=sfn.DefinitionBody.from_string(
                definition(map_concurrency, browser=browser, harness=bool(harness_arn))
            ),
            definition_substitutions=subs,
            role=role,
        )


class CollectSchedule(Construct):
    """`rqa-collect-daily` -> `rqa-collect` with `{trigger: schedule, scheduled_time}`, DISABLED."""

    def __init__(self, scope: Construct, construct_id: str, *, state_machine_arn: str) -> None:
        super().__init__(scope, construct_id)
        stack = Stack.of(self)
        schedule_arn = stack.format_arn(
            service="scheduler", resource="schedule", resource_name="default/" + SCHEDULE
        )
        self.role = roles.scheduler_role(
            self, schedule_arn=schedule_arn, state_machine_arn=state_machine_arn
        )
        self.schedule = scheduler.CfnSchedule(
            self,
            "Schedule",
            name=SCHEDULE,
            description="rqa-collect once a day; DISABLED until people measure the cost (H-43)",
            state="DISABLED",
            schedule_expression=SCHEDULE_EXPRESSION,
            schedule_expression_timezone=SCHEDULE_TIMEZONE,
            flexible_time_window=scheduler.CfnSchedule.FlexibleTimeWindowProperty(mode="OFF"),
            target=scheduler.CfnSchedule.TargetProperty(
                arn=state_machine_arn,
                role_arn=self.role.role_arn,
                input=json.dumps(
                    {"trigger": "schedule", "scheduled_time": "<aws.scheduler.scheduled-time>"}
                ),
                retry_policy=scheduler.CfnSchedule.RetryPolicyProperty(
                    maximum_retry_attempts=SCHEDULE_RETRIES
                ),
            ),
        )

"""State machine `rqa-collect` from ingest/sfn/collect.asl.json (13-infra-security-ops.md 3.5).

The ASL file is the source of truth; this construct only fills its `${...}` substitutions with
the Lambda and `rqa-ingest` ARNs and sets the Download Map's MaxConcurrency from context
`map_concurrency` (06-collect-dates.md 5.2). Without feature `playwright` the browser states
(`NeedsBrowser` · `RenderPage` · `NeedsRender`, Q03 14.3) are cut out, so browser rows reach
download unrendered and stay BLOCKED(manual_required) as in the 1st phase.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from aws_cdk import ArnFormat, Stack
from aws_cdk import aws_iam as iam
from aws_cdk import aws_stepfunctions as sfn
from constructs import Construct

from rqa_cdk import naming

REPO_ROOT = Path(__file__).resolve().parents[4]
ASL_FILE = REPO_ROOT / "ingest" / "sfn" / "collect.asl.json"
STATE_MACHINE = naming.name("collect")
INGEST_STATE_MACHINE = naming.name("ingest")
FUNCTION_KEYS = {
    "targets": "TargetsFunctionArn",
    "discover": "DiscoverFunctionArn",
    "download": "DownloadFunctionArn",
    "finalize": "FinalizeFunctionArn",
    "reason": "ReasonFunctionArn",
    "browser": "BrowserFunctionArn",
}
BROWSER_STATES = ("NeedsBrowser", "RenderPage", "NeedsRender")


def definition(map_concurrency: int, path: Path = ASL_FILE, *, browser: bool = True) -> str:
    """The ASL text with Download.MaxConcurrency = map_concurrency (and without the browser
    states when `browser` is False)."""
    asl: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    asl["States"]["Download"]["MaxConcurrency"] = map_concurrency
    if not browser:
        queue = asl["States"]["Download"]["Iterator"]["States"]["SourceQueue"]["Iterator"]
        states = queue["States"]
        for name in BROWSER_STATES:
            states.pop(name)
        states["Spacing"]["Next"] = "DownloadDocument"
        states["DownloadDocument"]["Next"] = "NeedsReason"
    return json.dumps(asl, ensure_ascii=False, separators=(",", ":"))


class CollectStateMachine(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        function_arns: Mapping[str, str],
        role: iam.IRole,
        map_concurrency: int,
    ) -> None:
        super().__init__(scope, construct_id)
        stack = Stack.of(self)
        ingest_arn = stack.format_arn(
            service="states",
            resource="stateMachine",
            resource_name=INGEST_STATE_MACHINE,
            arn_format=ArnFormat.COLON_RESOURCE_NAME,
        )
        subs = {FUNCTION_KEYS[k]: arn for k, arn in function_arns.items()}
        browser = "browser" in function_arns
        subs["IngestStateMachineArn"] = ingest_arn
        self.state_machine = sfn.StateMachine(
            self,
            "StateMachine",
            state_machine_name=STATE_MACHINE,
            definition_body=sfn.DefinitionBody.from_string(
                definition(map_concurrency, browser=browser)
            ),
            definition_substitutions=subs,
            role=role,
        )

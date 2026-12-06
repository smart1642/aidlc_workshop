"""State machine `rqa-ingest` from ingest/sfn/ingest.asl.json (07-parse-ingest-kb.md 8,
13-infra-security-ops.md 3.5).

The ASL file is the source of truth; this construct fills its `${...}` substitutions (the 3
Lambda ARNs, the registry table, the data bucket, the 2 Glue jobs of Q08, the KB IDs and Q09's
guard Lambda + the `rqa-revision` / `rqa-ops` topic ARNs) and sets
the MaxConcurrency of MapA and MapB (Q08) from context `map_concurrency`. The whole-run
TimeoutSeconds (12,600 s) is in the ASL. Inside MapA, `DocQueue` stays at 1 (versions of one
document in order, 07 8.2).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from aws_cdk import aws_iam as iam
from aws_cdk import aws_stepfunctions as sfn
from constructs import Construct

from rqa_cdk import naming

REPO_ROOT = Path(__file__).resolve().parents[4]
ASL_FILE = REPO_ROOT / "ingest" / "sfn" / "ingest.asl.json"
STATE_MACHINE = naming.name("ingest")
SUBSTITUTIONS = (
    "ManifestFunctionArn",
    "ParseFunctionArn",
    "RegistryTableName",
    "DataBucketName",
    "CompareFunctionArn",
    "KgProposeJobName",
    "AboxJobName",
    "CuratedJobName",
    "KbId",
    "KbDataSourceId",
    "GuardFunctionArn",
    "RevisionTopicArn",
    "OpsTopicArn",
)
# Q09: without feature `sns_revision` the revision notice states go (HasNotice -> ReleaseLock)
NOTICE_STATES = ("MarkNotified", "PublishRevision")


def definition(map_concurrency: int, path: Path = ASL_FILE, *, notice: bool = True) -> str:
    """The ASL text with MapA.MaxConcurrency = MapB.MaxConcurrency = map_concurrency; without
    `notice` (feature `sns_revision` off) `HasNotice` becomes a Pass to ReleaseLock and the
    MarkNotified / PublishRevision states are dropped (no notified_at without a mail)."""
    if map_concurrency < 1:
        raise ValueError("map_concurrency must be >= 1")
    asl: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    for state in ("MapA", "MapB"):
        asl["States"][state]["MaxConcurrency"] = map_concurrency
    if not notice:
        states = asl["States"]
        states["HasNotice"] = {
            "Type": "Pass",
            "Comment": "feature sns_revision off: no revision notice",
            "Next": states["HasNotice"]["Default"],
        }
        for name in NOTICE_STATES:
            del states[name]
    return json.dumps(asl, ensure_ascii=False, separators=(",", ":"))


class IngestStateMachine(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        substitutions: dict[str, str],
        role: iam.IRole,
        map_concurrency: int,
        notice: bool = True,
    ) -> None:
        super().__init__(scope, construct_id)
        missing = sorted(set(SUBSTITUTIONS) - set(substitutions))
        extra = sorted(set(substitutions) - set(SUBSTITUTIONS))
        if missing or extra:
            raise ValueError(
                "ingest ASL substitutions: missing " + str(missing) + " extra " + str(extra)
            )
        self.state_machine = sfn.StateMachine(
            self,
            "StateMachine",
            state_machine_name=STATE_MACHINE,
            definition_body=sfn.DefinitionBody.from_string(
                definition(map_concurrency, notice=notice)
            ),
            definition_substitutions=dict(substitutions),
            role=role,
        )

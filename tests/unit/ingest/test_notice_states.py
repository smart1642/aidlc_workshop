"""Q09 (07 17.3): the revision notice states of ingest.asl.json run against moto (DynamoDB + SNS
+ an SQS subscriber): a substantive change mails once, a second run of the same version and an
editorial-only change mail nothing. A tiny interpreter runs the real states (HasNotice ->
MarkNotified -> PublishRevision); no real AWS."""

from __future__ import annotations

import json
import re
from typing import Any

import pytest

from glue import notice as N
from rqa_common.adapters.dynamodb import DynamoRegistry
from tests.unit.glue.memsql import MemSql
from tests.unit.ingest.test_ingest_asl import ASL
from tests.unit.moto_aws import REGION, TABLE, data_stack

RUN = "ingest-2026-12-10"
PK = "DOC#MFDS#KGT-A"
SK = "VER#2026-01-01#" + "c" * 64
NOW = "2026-12-10T01:00:00Z"
STOP = "ReleaseLock"


def _path(doc: Any, path: str) -> Any:
    assert path.startswith("$")
    for part in [p for p in path[1:].split(".") if p]:
        doc = doc[part]
    return doc


def _resolve(params: Any, data: Any, ctx: dict[str, Any]) -> Any:
    if isinstance(params, dict):
        out = {}
        for key, value in params.items():
            if key.endswith(".$"):
                src = ctx if value.startswith("$$") else data
                out[key[:-2]] = _path(src, value[1:] if value.startswith("$$") else value)
            else:
                out[key] = _resolve(value, data, ctx)
        return out
    return params


def _is_set(doc: Any, path: str) -> tuple[bool, Any]:
    try:
        return True, _path(doc, path)
    except (KeyError, TypeError):
        return False, None


def _choice(state: dict[str, Any], data: Any) -> str:
    for rule in state["Choices"]:
        ok = True
        for cond in rule["And"]:
            present, value = _is_set(data, cond["Variable"])
            if "IsPresent" in cond:
                ok &= present == cond["IsPresent"]
            if "IsNull" in cond:
                ok &= present and ((value is None) == cond["IsNull"])
        if ok:
            return str(rule["Next"])
    return str(state["Default"])


class Machine:
    def __init__(self, db: Any, sns: Any, topic_arn: str) -> None:
        self.db, self.sns, self.topic_arn = db, sns, topic_arn

    def task(self, state: dict[str, Any], data: Any, ctx: dict[str, Any]) -> str:
        params = _resolve(state["Parameters"], data, ctx)
        try:
            if state["Resource"].endswith("dynamodb:updateItem"):
                params["TableName"] = TABLE
                self.db.update_item(**params)
            elif state["Resource"].endswith("sns:publish"):
                params["TopicArn"] = self.topic_arn
                self.sns.publish(**params)
            else:  # pragma: no cover - the notice states use only these two
                raise AssertionError(state["Resource"])
        except self.db.exceptions.ConditionalCheckFailedException:
            return str(state["Catch"][0]["Next"])
        return str(state.get("Next") or "")

    def run(self, states: dict[str, Any], start: str, data: Any) -> None:
        name = start
        ctx: dict[str, Any] = {"State": {"EnteredTime": NOW}}
        while name and name != STOP:
            state = states[name]
            kind = state["Type"]
            if kind == "Choice":
                name = _choice(state, data)
            elif kind == "Pass":
                name = "" if state.get("End") else str(state["Next"])
            elif kind == "Task":
                name = self.task(state, data, ctx)
            elif kind == "Map":
                inner = state["ItemProcessor"]
                for item in _path(data, state["ItemsPath"]):
                    sub = dict(ctx, Map={"Item": {"Value": item}})
                    self.run(
                        inner["States"],
                        inner["StartAt"],
                        _resolve(state["ItemSelector"], data, sub),
                    )
                name = str(state["Next"])
            else:  # pragma: no cover
                raise AssertionError(kind)


def _summary(registry: Any, status: str = "REVISED") -> dict[str, Any]:
    sql = MemSql()
    sql.changes = [{"clause_key": "MFDS/KGT-A/제3조", "change_type": "modified", "summary": "기한"}]
    notice, skipped = N.build(
        run_id=RUN,
        trigger="schedule",
        revisions=[
            {
                "doc_id": "KGT-A",
                "source": "MFDS",
                "registry_sk": SK,
                "version_id": "2026-01-01",
                "from_ver": "2025-01-01",
                "status": status,
                "revision_counts": {"substantive": 1},
            }
        ],
        loaded=[{"pk": PK, "sk": SK}],
        review_kinds={},
        registry=registry,
        sql=sql,
    )
    return {"load_summary": {"summary": {"notice": notice, "notice_skipped": skipped}}}


def _put(db: Any, sk: str) -> None:
    item = {"PK": {"S": PK}, "SK": {"S": sk}, "doc_status": {"S": "final"}}
    db.put_item(TableName=TABLE, Item=item)


def _received(sqs: Any, url: str) -> list[dict[str, Any]]:
    out = []
    while True:
        got = sqs.receive_message(QueueUrl=url, MaxNumberOfMessages=10).get("Messages", [])
        if not got:
            return out
        for m in got:
            out.append(json.loads(m["Body"]))
            sqs.delete_message(QueueUrl=url, ReceiptHandle=m["ReceiptHandle"])


def test_one_mail_per_substantive_revision(monkeypatch: pytest.MonkeyPatch) -> None:
    import boto3

    with data_stack(monkeypatch) as (db, _s3):
        sns = boto3.client("sns", region_name=REGION)
        sqs = boto3.client("sqs", region_name=REGION)
        topic = sns.create_topic(Name="rqa-revision")["TopicArn"]
        url = sqs.create_queue(QueueName="mail")["QueueUrl"]
        queue_arn = sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["QueueArn"])[
            "Attributes"
        ]["QueueArn"]
        sns.subscribe(TopicArn=topic, Protocol="sqs", Endpoint=queue_arn)
        registry = DynamoRegistry(TABLE, client=db)
        _put(db, SK)
        machine = Machine(db, sns, topic)
        states = ASL["States"]

        machine.run(states, "HasNotice", _summary(registry))
        (mail,) = _received(sqs, url)
        assert re.match(r"^\[rqa\] revision 1 - " + RUN + "$", mail["Subject"])
        assert mail["Message"].splitlines()[0].startswith("RQA " + RUN + " | 개정 1")
        assert registry.get(PK, SK)["notified_at"] == NOW

        # the same version again (a retry or the next run): glue builds no notice
        again = _summary(registry)
        assert again["load_summary"]["summary"]["notice"] is None
        machine.run(states, "HasNotice", again)
        assert _received(sqs, url) == []

        # an editorial-only change on another version: no notice, no mail
        _put(db, "VER#2026-02-01#d")
        editorial = _summary(registry, status="EDITORIAL")
        assert editorial["load_summary"]["summary"]["notice_skipped"] == "no_substantive_change"
        machine.run(states, "HasNotice", editorial)
        assert _received(sqs, url) == []

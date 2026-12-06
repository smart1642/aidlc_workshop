"""rqa_common.adapters.s3 / dynamodb on moto (03-architecture.md 5, 04-data-model.md 3)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

pytest.importorskip("moto")

from rqa_common import ports
from rqa_common.adapters.dynamodb import DynamoRegistry, from_dynamo, to_dynamo
from rqa_common.adapters.s3 import S3ObjectStore
from rqa_common.errors import ConfigError, InvalidError, NotFoundError, RqaError
from tests.unit.moto_aws import BUCKET, TABLE, data_stack


@pytest.fixture
def aws(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, Any]]:
    with data_stack(monkeypatch) as clients:
        yield clients


def test_s3_object_store(aws: Any) -> None:
    store = S3ObjectStore()
    assert isinstance(store, ports.ObjectStore)
    store.put("raw/A/x.pdf", b"%PDF", content_type="application/pdf")
    store.put("raw/A/y.txt", b"y")
    assert store.get("raw/A/x.pdf") == b"%PDF"
    assert aws[1].head_object(Bucket=BUCKET, Key="raw/A/x.pdf")["ContentType"] == "application/pdf"
    assert sorted(store.list("raw/A/")) == ["raw/A/x.pdf", "raw/A/y.txt"]
    assert store.exists("raw/A/x.pdf")
    assert not store.exists("raw/A/none")
    store.delete("raw/A/y.txt")
    assert list(store.list("raw/A/")) == ["raw/A/x.pdf"]
    with pytest.raises(NotFoundError):
        store.get("raw/none")
    with pytest.raises(RqaError):
        list(S3ObjectStore(bucket="no-such-bucket-x").list("a"))
    with pytest.raises(RqaError):
        S3ObjectStore(bucket="no-such-bucket-x").put("a", b"x")
    with pytest.raises(RqaError):
        S3ObjectStore(bucket="no-such-bucket-x").delete("a")


def test_registry_get_query_and_types(aws: Any) -> None:
    reg = DynamoRegistry()
    assert isinstance(reg, ports.Registry)
    item = {
        "PK": "DOC#A#d",
        "SK": "VER#2026-01-01#h",
        "confidence": 0.95,
        "version_ord": 20260101001,
        "check_codes": ["a"],
        "ok": True,
        "none": None,
        "nested": {"x": 1.5},
    }
    reg.transact([{"Put": {"Item": item}}])
    assert reg.get("DOC#A#d", "VER#2026-01-01#h") == item
    assert reg.get("DOC#A#d", "LATEST") is None
    reg.transact(
        [
            {
                "Put": {
                    "Item": {
                        "PK": "DOC#A#d",
                        "SK": "RES#r1#S1",
                        "res_run_id": "r1",
                        "site_code": "S1",
                    }
                }
            }
        ]
    )
    assert [r["SK"] for r in reg.query("DOC#A#d")] == ["RES#r1#S1", "VER#2026-01-01#h"]
    assert [r["SK"] for r in reg.query("DOC#A#d", "VER#")] == ["VER#2026-01-01#h"]
    assert [r["site_code"] for r in reg.query("r1", index="GSI2")] == ["S1"]
    with pytest.raises(InvalidError):
        reg.query("x", index="GSI9")


def test_registry_query_pages(aws: Any) -> None:
    reg = DynamoRegistry()
    big = "x" * 300_000
    for i in range(5):
        reg.transact([{"Put": {"Item": {"PK": "P", "SK": "S" + str(i), "blob": big}}}])
    assert len(reg.query("P")) == 5  # > 1 MB: more than one page


def test_transaction_conditions_and_cancel_reasons(aws: Any) -> None:
    reg = DynamoRegistry()
    put = {
        "Put": {
            "Item": {"PK": "P", "SK": "VER#1"},
            "ConditionExpression": "attribute_not_exists(SK)",
        }
    }
    reg.transact([put])
    with pytest.raises(ports.TransactionCanceled) as e:
        reg.transact([put, {"Put": {"Item": {"PK": "P", "SK": "RES#1"}}}])
    assert e.value.reasons == ["ConditionalCheckFailed", None]
    assert reg.get("P", "RES#1") is None  # all or nothing
    upd = {
        "Update": {
            "Key": {"PK": "P", "SK": "VER#1"},
            "UpdateExpression": "SET valid_to = :v",
            "ExpressionAttributeValues": {":v": 20260101},
        }
    }
    reg.transact([upd])
    assert reg.get("P", "VER#1") == {"PK": "P", "SK": "VER#1", "valid_to": 20260101}
    with pytest.raises(InvalidError):
        reg.transact([{"Put": {}, "Delete": {}}])
    with pytest.raises(RqaError):
        DynamoRegistry(table="no-such-table").transact([{"Put": {"Item": {"PK": "a", "SK": "b"}}}])
    with pytest.raises(RqaError):
        DynamoRegistry(table="no-such-table").get("a", "b")
    with pytest.raises(RqaError):
        DynamoRegistry(table="no-such-table").query("a")


def test_profile_aws_builds_both_adapters(aws: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    rt = ports.runtime("aws")
    assert isinstance(rt.object_store, S3ObjectStore)
    assert isinstance(rt.registry, DynamoRegistry)
    assert rt.registry.table == TABLE
    # P06 adds llm / vector_search; building them needs no KB ID, region or AWS call.
    from rqa_common.adapters.bedrock import BedrockLLM
    from rqa_common.adapters.bedrock_kb import BedrockKb

    assert isinstance(rt.llm, BedrockLLM)
    assert isinstance(rt.vector_search, BedrockKb)
    assert rt.sql is None


def test_missing_names_and_value_conversion(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RQA_DATA_BUCKET", raising=False)
    monkeypatch.delenv("RQA_REGISTRY_TABLE", raising=False)
    with pytest.raises(ConfigError):
        S3ObjectStore(client=object())
    with pytest.raises(ConfigError):
        DynamoRegistry(client=object())
    from decimal import Decimal

    assert to_dynamo({"a": [1.5, True, None, (2,)]}) == {"a": [Decimal("1.5"), True, None, [2]]}
    assert from_dynamo({"a": [Decimal("2"), Decimal("0.5")], "b": {Decimal("1")}}) == {
        "a": [2, 0.5],
        "b": [1],
    }
    err = ports.TransactionCanceled(["X", None])
    assert "X, None" in str(err)

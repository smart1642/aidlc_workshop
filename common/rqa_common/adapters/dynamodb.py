"""`Registry` port on DynamoDB `rqa-registry` (03-architecture.md 5, 04-data-model.md 3, P02).

Callers pass plain Python values; this adapter adds the type descriptors (floats travel as
Decimal and come back as int/float) and the table name. `get` reads strongly consistent (the
collect judgement reads LATEST that way, 04 3.5). `query(index=...)` reads a GSI (eventually
consistent, for screens and CSV only). A cancelled TransactWriteItems raises
ports.TransactionCanceled with one reason code per op.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Any, Optional

from rqa_common.config import settings
from rqa_common.errors import ConfigError, InvalidError, from_boto
from rqa_common.ports import TransactionCanceled

# Partition / sort key attribute of each secondary index (04-data-model.md 3.4).
INDEX_KEYS: dict[str, tuple[str, str]] = {
    "GSI1": ("status", "fetched_at"),
    "GSI2": ("res_run_id", "site_code"),
}
_TYPED_KEYS = ("Item", "Key", "ExpressionAttributeValues")


def to_dynamo(value: Any) -> Any:
    """Floats -> Decimal (DynamoDB has no float), recursively."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, Mapping):
        return {k: to_dynamo(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_dynamo(v) for v in value]
    return value


def from_dynamo(value: Any) -> Any:
    """Decimal -> int when integral, else float, recursively."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, Mapping):
        return {k: from_dynamo(v) for k, v in value.items()}
    if isinstance(value, (list, set, tuple)):
        return [from_dynamo(v) for v in value]
    return value


class DynamoRegistry:
    def __init__(self, table: Optional[str] = None, client: Any = None) -> None:
        self.table = table or settings().registry_table
        if not self.table:
            raise ConfigError("RQA_REGISTRY_TABLE is not set")
        if client is None:
            import boto3

            client = boto3.client("dynamodb")
        from boto3.dynamodb.types import TypeDeserializer, TypeSerializer

        self._db = client
        self._ser = TypeSerializer()
        self._de = TypeDeserializer()

    def _typed(self, item: Mapping[str, Any]) -> dict[str, Any]:
        return {k: self._ser.serialize(to_dynamo(v)) for k, v in item.items()}

    def _plain(self, item: Mapping[str, Any]) -> dict[str, Any]:
        return {k: from_dynamo(self._de.deserialize(v)) for k, v in item.items()}

    def get(self, pk: str, sk: str) -> Optional[dict[str, Any]]:
        try:
            out = self._db.get_item(
                TableName=self.table, Key=self._typed({"PK": pk, "SK": sk}), ConsistentRead=True
            )
        except Exception as e:
            raise from_boto(e) from e
        item = out.get("Item")
        return self._plain(item) if item else None

    def query(
        self, pk: str, sk_prefix: Optional[str] = None, *, index: Optional[str] = None
    ) -> list[dict[str, Any]]:
        if index is not None and index not in INDEX_KEYS:
            raise InvalidError("unknown registry index: " + repr(index))
        pk_name, sk_name = INDEX_KEYS[index] if index else ("PK", "SK")
        cond = "#pk = :pk"
        names = {"#pk": pk_name}
        values: dict[str, Any] = {":pk": pk}
        if sk_prefix is not None:
            cond += " AND begins_with(#sk, :sk)"
            names["#sk"] = sk_name
            values[":sk"] = sk_prefix
        args: dict[str, Any] = {
            "TableName": self.table,
            "KeyConditionExpression": cond,
            "ExpressionAttributeNames": names,
            "ExpressionAttributeValues": self._typed(values),
        }
        if index:
            args["IndexName"] = index
        else:
            args["ConsistentRead"] = True
        rows: list[dict[str, Any]] = []
        try:
            while True:
                out = self._db.query(**args)
                rows.extend(self._plain(i) for i in out.get("Items", []))
                if "LastEvaluatedKey" not in out:
                    return rows
                args["ExclusiveStartKey"] = out["LastEvaluatedKey"]
        except Exception as e:
            raise from_boto(e) from e

    def transact(self, ops: list[dict[str, Any]]) -> None:
        items = []
        for op in ops:
            if len(op) != 1:
                raise InvalidError("one action per transaction op")
            ((action, body),) = op.items()
            body = dict(body)
            body.setdefault("TableName", self.table)
            for key in _TYPED_KEYS:
                if key in body:
                    body[key] = self._typed(body[key])
            items.append({action: body})
        try:
            self._db.transact_write_items(TransactItems=items)
        except Exception as e:
            if getattr(e, "response", {}).get("Error", {}).get("Code") == (
                "TransactionCanceledException"
            ):
                reasons = e.response.get("CancellationReasons") or []  # type: ignore[attr-defined]
                codes = [None if r.get("Code") in (None, "None") else r["Code"] for r in reasons]
                raise TransactionCanceled(codes or [None] * len(items)) from e
            raise from_boto(e) from e

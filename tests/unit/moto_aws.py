"""moto stand-ins for the data stack (no real AWS): the registry table and the data bucket.

Shapes follow infra/cdk/rqa_cdk/stacks/data.py (PK/SK + sparse GSI1/GSI2) so condition and
transaction semantics are tested against DynamoDB rules, not the in-memory fake.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

REGION = "ap-northeast-2"
TABLE = "rqa-registry"
BUCKET = "rqa-data-111111111111"
FAKE_ENV = {
    "AWS_ACCESS_KEY_ID": "testing",
    "AWS_SECRET_ACCESS_KEY": "testing",
    "AWS_SESSION_TOKEN": "testing",
    "AWS_DEFAULT_REGION": REGION,
    "RQA_REGISTRY_TABLE": TABLE,
    "RQA_DATA_BUCKET": BUCKET,
}


def _s(name: str) -> dict[str, str]:
    return {"AttributeName": name, "AttributeType": "S"}


@contextmanager
def data_stack(monkeypatch: Any) -> Iterator[tuple[Any, Any]]:
    """(dynamodb client, s3 client) inside moto, with the table and the bucket created."""
    import boto3
    from moto import mock_aws

    for key, value in FAKE_ENV.items():
        monkeypatch.setenv(key, value)
    with mock_aws():
        db = boto3.client("dynamodb", region_name=REGION)
        db.create_table(
            TableName=TABLE,
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[
                _s(n) for n in ("PK", "SK", "status", "fetched_at", "res_run_id", "site_code")
            ],
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": name,
                    "KeySchema": [
                        {"AttributeName": pk, "KeyType": "HASH"},
                        {"AttributeName": sk, "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
                for name, pk, sk in (
                    ("GSI1", "status", "fetched_at"),
                    ("GSI2", "res_run_id", "site_code"),
                )
            ],
        )
        s3 = boto3.client("s3", region_name=REGION)
        s3.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION})
        yield db, s3

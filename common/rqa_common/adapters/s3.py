"""`ObjectStore` port on Amazon S3 (03-architecture.md 5, P02). Bucket from RQA_DATA_BUCKET.

Encryption is the bucket default (SSE-KMS `alias/rqa-data`, 13-infra-security-ops.md); the adapter
does not pass keys. AWS errors become rqa errors (rqa_common.errors.from_boto).
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, Optional

from rqa_common.config import settings
from rqa_common.errors import ConfigError, NotFoundError, from_boto


class S3ObjectStore:
    def __init__(self, bucket: Optional[str] = None, client: Any = None) -> None:
        self.bucket = bucket or settings().data_bucket
        if not self.bucket:
            raise ConfigError("RQA_DATA_BUCKET is not set")
        if client is None:
            import boto3

            client = boto3.client("s3")
        self._s3 = client

    def get(self, key: str) -> bytes:
        try:
            body = self._s3.get_object(Bucket=self.bucket, Key=key)["Body"]
            data: bytes = body.read()
            return data
        except self._s3.exceptions.NoSuchKey:
            raise NotFoundError("no object " + key) from None
        except Exception as e:
            raise from_boto(e) from e

    def put(self, key: str, data: bytes, *, content_type: Optional[str] = None) -> None:
        args: dict[str, Any] = {"Bucket": self.bucket, "Key": key, "Body": data}
        if content_type:
            args["ContentType"] = content_type
        try:
            self._s3.put_object(**args)
        except Exception as e:
            raise from_boto(e) from e

    def list(self, prefix: str) -> Iterator[str]:
        try:
            pages = self._s3.get_paginator("list_objects_v2").paginate(
                Bucket=self.bucket, Prefix=prefix
            )
            for page in pages:
                for obj in page.get("Contents", []):
                    yield str(obj["Key"])
        except Exception as e:
            raise from_boto(e) from e

    def exists(self, key: str) -> bool:
        try:
            self._s3.head_object(Bucket=self.bucket, Key=key)
            return True
        except Exception as e:
            code = getattr(e, "response", {}).get("Error", {}).get("Code")
            if code in ("404", "NoSuchKey", "NotFound"):
                return False
            raise from_boto(e) from e

    def delete(self, key: str) -> None:
        try:
            self._s3.delete_object(Bucket=self.bucket, Key=key)
        except Exception as e:
            raise from_boto(e) from e

"""Aurora Data API wrapper (03-architecture.md 5, received 02 4.4).

- formatRecordsAs=JSON, `:name` parameters only; never build SQL by joining strings.
- DatabaseResumingException (0 ACU wake-up): exponential back-off base * 2**n, capped at 8 s,
  then UnavailableError. The signature default is 3 retries (2 + 4 + 8 = 14 s); callers pass the
  start value `aurora.resume_retries: 5` from config/thresholds.yaml (2·4·8·8·8 = 30 s).
- Lists go as a PostgreSQL array literal string: write `:name::text[]` in the SQL.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import date, datetime, timezone
from typing import Any, Callable, Optional

from rqa_common.errors import InvalidError, RqaError, UnavailableError, boto_error_code, from_boto

RESUMING_CODE = "DatabaseResumingException"
RESUME_MAX_S = 8.0
BATCH_CHUNK = 500
_PARAM_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_ORDER_BY_RE = re.compile(r"\border\s+by\b", re.IGNORECASE)
_PAGE_KEYS = ("_limit", "_offset")


def _array_literal(values: Sequence[Any]) -> str:
    items = []
    for value in values:
        if value is None:
            items.append("NULL")
            continue
        if not isinstance(value, str):
            raise InvalidError("list parameters hold strings only (text[])")
        items.append('"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"')
    return "{" + ",".join(items) + "}"


def _sql_value(name: str, value: Any) -> dict[str, Any]:
    param: dict[str, Any] = {"name": name}
    if value is None:
        param["value"] = {"isNull": True}
    elif isinstance(value, bool):
        param["value"] = {"booleanValue": value}
    elif isinstance(value, int):
        param["value"] = {"longValue": value}
    elif isinstance(value, float):
        param["value"] = {"doubleValue": value}
    elif isinstance(value, str):
        param["value"] = {"stringValue": value}
    elif isinstance(value, dict):
        param["value"] = {"stringValue": json.dumps(value, ensure_ascii=False, sort_keys=True)}
        param["typeHint"] = "JSON"
    elif isinstance(value, (list, tuple)):
        param["value"] = {"stringValue": _array_literal(value)}
    elif isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        param["value"] = {"stringValue": value.isoformat(sep=" ", timespec="microseconds")}
        param["typeHint"] = "TIMESTAMP"
    elif isinstance(value, date):
        param["value"] = {"stringValue": value.isoformat()}
        param["typeHint"] = "DATE"
    else:
        raise InvalidError(
            "unsupported SQL parameter type for " + name + ": " + type(value).__name__
        )
    return param


def to_sql_params(params: Optional[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Python values -> Data API parameters (int, str, bool, None, dict->jsonb, list->text[],
    float, date, datetime)."""
    out = []
    for name, value in (params or {}).items():
        if not isinstance(name, str) or not _PARAM_NAME_RE.match(name):
            raise InvalidError("invalid SQL parameter name: " + repr(name))
        out.append(_sql_value(name, value))
    return out


class DataApi:
    """Data API client for one cluster and one role secret."""

    def __init__(
        self,
        cluster_arn: str,
        secret_arn: str,
        database: str = "rqa",
        *,
        client: Any = None,
        resume_retries: int = 3,
        resume_base_s: float = 2.0,
        sleep: Callable[[float], None] = time.sleep,
        transaction_id: Optional[str] = None,
    ) -> None:
        if not cluster_arn or not secret_arn:
            raise InvalidError("cluster_arn and secret_arn are required")
        if resume_retries < 0 or resume_base_s < 0:
            raise InvalidError("resume_retries and resume_base_s must not be negative")
        self.cluster_arn = cluster_arn
        self.secret_arn = secret_arn
        self.database = database
        self.resume_retries = resume_retries
        self.resume_base_s = resume_base_s
        self._sleep = sleep
        self._client = client
        self._transaction_id = transaction_id

    @property
    def client(self) -> Any:
        if self._client is None:  # pragma: no cover - needs boto3 (extra `aws`)
            import boto3

            self._client = boto3.client("rds-data")
        return self._client

    def _base(self) -> dict[str, Any]:
        base: dict[str, Any] = {
            "resourceArn": self.cluster_arn,
            "secretArn": self.secret_arn,
            "database": self.database,
        }
        if self._transaction_id:
            base["transactionId"] = self._transaction_id
        return base

    def resume_waits(self) -> list[float]:
        """The back-off waits in seconds for DatabaseResumingException."""
        return [
            min(self.resume_base_s * (2**attempt), RESUME_MAX_S)
            for attempt in range(self.resume_retries)
        ]

    def _call(self, method: str, **kwargs: Any) -> dict[str, Any]:
        waits = self.resume_waits()
        attempt = 0
        while True:
            try:
                response: dict[str, Any] = getattr(self.client, method)(**kwargs)
                return response
            except RqaError:
                raise
            except Exception as e:
                code = boto_error_code(e)
                if code is None:
                    raise
                if code == RESUMING_CODE:
                    if attempt < len(waits):
                        self._sleep(waits[attempt])
                        attempt += 1
                        continue
                    raise UnavailableError(
                        "Aurora is resuming; retries used up", hint="try again later"
                    ) from e
                raise from_boto(e) from e

    def query(self, sql: str, params: Optional[Mapping[str, Any]] = None) -> list[dict[str, Any]]:
        """Rows as dicts (formatRecordsAs=JSON)."""
        response = self._call(
            "execute_statement",
            sql=sql,
            parameters=to_sql_params(params),
            formatRecordsAs="JSON",
            **self._base(),
        )
        records = response.get("formattedRecords")
        if not records:
            return []
        rows: list[dict[str, Any]] = json.loads(records)
        return rows

    def query_paged(
        self, sql: str, params: Optional[Mapping[str, Any]] = None, page_size: int = 200
    ) -> list[dict[str, Any]]:
        """Read past the result size limit page by page. The SQL needs ORDER BY."""
        if not _ORDER_BY_RE.search(sql):
            raise InvalidError("query_paged needs ORDER BY")
        if page_size < 1:
            raise InvalidError("page_size must be at least 1")
        base = dict(params or {})
        if any(key in base for key in _PAGE_KEYS):
            raise InvalidError("_limit and _offset are reserved parameter names")
        paged_sql = sql.rstrip().rstrip(";") + " LIMIT :_limit OFFSET :_offset"
        rows: list[dict[str, Any]] = []
        offset = 0
        while True:
            page = self.query(paged_sql, {**base, "_limit": page_size, "_offset": offset})
            rows.extend(page)
            if len(page) < page_size:
                return rows
            offset += page_size

    def execute(self, sql: str, params: Optional[Mapping[str, Any]] = None) -> int:
        """Number of rows changed."""
        response = self._call(
            "execute_statement", sql=sql, parameters=to_sql_params(params), **self._base()
        )
        return int(response.get("numberOfRecordsUpdated", 0))

    def batch(
        self, sql: str, param_sets: Sequence[Mapping[str, Any]], chunk: int = BATCH_CHUNK
    ) -> int:
        """Run one statement for many parameter sets, `chunk` sets per call. Returns sets run."""
        if chunk < 1:
            raise InvalidError("chunk must be at least 1")
        done = 0
        for start in range(0, len(param_sets), chunk):
            part = param_sets[start : start + chunk]
            self._call(
                "batch_execute_statement",
                sql=sql,
                parameterSets=[to_sql_params(p) for p in part],
                **self._base(),
            )
            done += len(part)
        return done

    @contextmanager
    def transaction(self) -> Iterator[DataApi]:
        """Commit on success, roll back and re-raise on any exception."""
        if self._transaction_id:
            raise InvalidError("nested transactions are not supported")
        base = self._base()
        response = self._call(
            "begin_transaction",
            resourceArn=base["resourceArn"],
            secretArn=base["secretArn"],
            database=base["database"],
        )
        transaction_id = str(response["transactionId"])
        inner = DataApi(
            self.cluster_arn,
            self.secret_arn,
            self.database,
            client=self.client,
            resume_retries=self.resume_retries,
            resume_base_s=self.resume_base_s,
            sleep=self._sleep,
            transaction_id=transaction_id,
        )
        try:
            yield inner
        except BaseException:
            self._call(
                "rollback_transaction",
                resourceArn=self.cluster_arn,
                secretArn=self.secret_arn,
                transactionId=transaction_id,
            )
            raise
        self._call(
            "commit_transaction",
            resourceArn=self.cluster_arn,
            secretArn=self.secret_arn,
            transactionId=transaction_id,
        )

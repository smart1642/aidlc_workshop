"""rqa_common.aurora.DataApi with a fake rds-data client (no AWS)."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Any

import pytest

from rqa_common.aurora import DataApi, to_sql_params
from rqa_common.errors import ForbiddenError, InvalidError, UnavailableError

pytestmark = pytest.mark.py39

ARN = "arn:aws:rds:ap-northeast-2:111111111111:cluster:rqa"
SECRET = "arn:aws:secretsmanager:ap-northeast-2:111111111111:secret:rqa/aurora-etl"


class ClientError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.response = {"Error": {"Code": code}}


class FakeRdsData:
    """Records calls; `fail` holds error codes to raise before answering."""

    def __init__(self, rows: Any = None, fail: Any = ()) -> None:
        self.rows = rows if rows is not None else []
        self.fail = list(fail)
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def _maybe_fail(self) -> None:
        if self.fail:
            raise ClientError(self.fail.pop(0))

    def execute_statement(self, **kw: Any) -> dict[str, Any]:
        self.calls.append(("execute_statement", kw))
        self._maybe_fail()
        if "formatRecordsAs" in kw:
            offset = next(
                (p["value"]["longValue"] for p in kw["parameters"] if p["name"] == "_offset"), None
            )
            if offset is not None:
                limit = next(
                    p["value"]["longValue"] for p in kw["parameters"] if p["name"] == "_limit"
                )
                page = self.rows[offset : offset + limit]
                return {"formattedRecords": json.dumps(page)}
            return {"formattedRecords": json.dumps(self.rows)} if self.rows else {}
        return {"numberOfRecordsUpdated": 2}

    def batch_execute_statement(self, **kw: Any) -> dict[str, Any]:
        self.calls.append(("batch_execute_statement", kw))
        self._maybe_fail()
        return {"updateResults": [{} for _ in kw["parameterSets"]]}

    def begin_transaction(self, **kw: Any) -> dict[str, Any]:
        self.calls.append(("begin_transaction", kw))
        return {"transactionId": "tx-1"}

    def commit_transaction(self, **kw: Any) -> dict[str, Any]:
        self.calls.append(("commit_transaction", kw))
        return {}

    def rollback_transaction(self, **kw: Any) -> dict[str, Any]:
        self.calls.append(("rollback_transaction", kw))
        return {}


def _api(client: FakeRdsData, **kw: Any) -> tuple[DataApi, list[float]]:
    waits: list[float] = []
    return DataApi(ARN, SECRET, client=client, sleep=waits.append, **kw), waits


def test_query_returns_rows_and_sends_named_params() -> None:
    client = FakeRdsData(rows=[{"doc_id": "MFDS-GMP-REG"}])
    api, _ = _api(client)
    assert api.query("SELECT doc_id FROM meta.clause WHERE doc_id = :d", {"d": "MFDS-GMP-REG"}) == [
        {"doc_id": "MFDS-GMP-REG"}
    ]
    _, kw = client.calls[0]
    assert kw["formatRecordsAs"] == "JSON"
    assert kw["database"] == "rqa"
    assert kw["parameters"] == [{"name": "d", "value": {"stringValue": "MFDS-GMP-REG"}}]
    assert "transactionId" not in kw
    assert api.query("SELECT 1") == [{"doc_id": "MFDS-GMP-REG"}]
    assert DataApi(ARN, SECRET, client=FakeRdsData()).query("SELECT 1") == []


def test_execute_and_batch_chunks() -> None:
    client = FakeRdsData()
    api, _ = _api(client)
    assert api.execute("UPDATE t SET a = :a", {"a": 1}) == 2
    assert api.batch("INSERT INTO t VALUES (:a)", [{"a": i} for i in range(5)], chunk=2) == 5
    sizes = [
        len(kw["parameterSets"]) for name, kw in client.calls if name == "batch_execute_statement"
    ]
    assert sizes == [2, 2, 1]
    with pytest.raises(InvalidError):
        api.batch("x", [], chunk=0)


def test_resuming_backoff_then_success() -> None:
    client = FakeRdsData(rows=[{"x": 1}], fail=["DatabaseResumingException"] * 2)
    api, waits = _api(client, resume_retries=5)
    assert api.query("SELECT 1") == [{"x": 1}]
    assert waits == [2.0, 4.0]
    assert api.resume_waits() == [2.0, 4.0, 8.0, 8.0, 8.0]  # cap 8 s, about 30 s in total


def test_resuming_retries_used_up() -> None:
    client = FakeRdsData(fail=["DatabaseResumingException"] * 4)
    api, waits = _api(client)  # default 3 retries: 2 + 4 + 8 = 14 s
    with pytest.raises(UnavailableError):
        api.execute("UPDATE t SET a = 1")
    assert waits == [2.0, 4.0, 8.0]


def test_other_aws_errors_are_mapped_and_plain_errors_propagate() -> None:
    api, _ = _api(FakeRdsData(fail=["AccessDeniedException"]))
    with pytest.raises(ForbiddenError):
        api.query("SELECT 1")

    class Broken:
        def execute_statement(self, **kw: Any) -> None:
            raise KeyError("boom")

    with pytest.raises(KeyError):
        DataApi(ARN, SECRET, client=Broken()).execute("SELECT 1")


def test_query_paged_reads_every_page() -> None:
    rows = [{"n": i} for i in range(5)]
    client = FakeRdsData(rows=rows)
    api, _ = _api(client)
    assert api.query_paged("SELECT n FROM t ORDER BY n;", page_size=2) == rows
    sqls = [kw["sql"] for _, kw in client.calls]
    assert all(s.endswith("ORDER BY n LIMIT :_limit OFFSET :_offset") for s in sqls)
    assert len(sqls) == 3


@pytest.mark.parametrize(
    ("sql", "params", "page_size"),
    [
        ("SELECT n FROM t", None, 2),
        ("SELECT n FROM t ORDER BY n", {"_limit": 1}, 2),
        ("SELECT 1 ORDER BY 1", None, 0),
    ],
)
def test_query_paged_rejects(sql: str, params: Any, page_size: int) -> None:
    api, _ = _api(FakeRdsData())
    with pytest.raises(InvalidError):
        api.query_paged(sql, params, page_size=page_size)


def test_transaction_commit_and_rollback() -> None:
    client = FakeRdsData()
    api, _ = _api(client)
    with api.transaction() as tx:
        tx.execute("UPDATE t SET a = 1")
    names = [name for name, _ in client.calls]
    assert names == ["begin_transaction", "execute_statement", "commit_transaction"]
    assert client.calls[1][1]["transactionId"] == "tx-1"

    client2 = FakeRdsData()
    api2, _ = _api(client2)
    with pytest.raises(RuntimeError), api2.transaction() as tx:
        raise RuntimeError("fail inside")
    assert [name for name, _ in client2.calls] == ["begin_transaction", "rollback_transaction"]
    with pytest.raises(InvalidError), tx.transaction():
        pass


def test_constructor_checks() -> None:
    with pytest.raises(InvalidError):
        DataApi("", SECRET, client=FakeRdsData())
    with pytest.raises(InvalidError):
        DataApi(ARN, SECRET, client=FakeRdsData(), resume_retries=-1)


def test_to_sql_params_types() -> None:
    params = to_sql_params(
        {
            "n": None,
            "b": True,
            "i": 7,
            "f": 0.5,
            "s": "가",
            "j": {"b": 1, "a": "x"},
            "l": ["a", 'q"t', None],
            "d": date(2026, 3, 1),
            "t": datetime(2026, 3, 1, 9, 0, tzinfo=timezone.utc),
        }
    )
    by_name = {p["name"]: p for p in params}
    assert by_name["n"]["value"] == {"isNull": True}
    assert by_name["b"]["value"] == {"booleanValue": True}
    assert by_name["i"]["value"] == {"longValue": 7}
    assert by_name["f"]["value"] == {"doubleValue": 0.5}
    assert by_name["j"] == {
        "name": "j",
        "value": {"stringValue": '{"a": "x", "b": 1}'},
        "typeHint": "JSON",
    }
    assert by_name["l"]["value"] == {"stringValue": '{"a","q\\"t",NULL}'}
    assert by_name["d"]["typeHint"] == "DATE"
    assert by_name["t"]["value"] == {"stringValue": "2026-03-01 09:00:00.000000"}
    assert to_sql_params(None) == []


@pytest.mark.parametrize("params", [{"bad name": 1}, {"x": object()}, {"x": [1, 2]}, {"1x": 1}])
def test_to_sql_params_rejects(params: dict[str, Any]) -> None:
    with pytest.raises(InvalidError):
        to_sql_params(params)

"""Fake rds-data and secretsmanager clients for the DDL runner tests (no AWS, no database).

FakeRdsData understands only the SQL that rqa_cdk.ddl sends: the wake-up SELECT, the ledger
statements and pg_roles lookups. Everything else is recorded as executed. Statements run inside a
transaction are kept until commit, so a failing file leaves no ledger row.
"""

from __future__ import annotations

import json
from typing import Any

CLUSTER = "arn:aws:rds:ap-northeast-2:111111111111:cluster:rqa-aurora"
MASTER = "arn:aws:secretsmanager:ap-northeast-2:111111111111:secret:rqa-master"


class ClientError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.response = {"Error": {"Code": code}}


def _params(kw: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for p in kw.get("parameters", []):
        (value,) = p["value"].values()
        out[p["name"]] = value
    return out


class FakeRdsData:
    def __init__(
        self, *, resuming: int = 0, roles: tuple[str, ...] = (), fail_on: str = ""
    ) -> None:
        self.resuming = resuming
        self.roles = set(roles)
        self.fail_on = fail_on
        self.ledger: dict[int, dict[str, Any]] = {}
        self.ledger_table = False
        self.executed: list[str] = []
        self._tx: dict[str, list[tuple[str, dict[str, Any]]]] = {}
        self.commits = 0
        self.rollbacks = 0

    # --- statement handling -------------------------------------------------------------------
    def _run(self, sql: str, params: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
        if self.fail_on and self.fail_on in sql:
            raise ClientError("BadRequestException")
        if sql == "SELECT 1 AS one":
            if self.resuming:
                self.resuming -= 1
                raise ClientError("DatabaseResumingException")
            return [{"one": 1}], 0
        if sql.startswith("SELECT 1 AS one FROM pg_roles"):
            return ([{"one": 1}] if params["name"] in self.roles else []), 0
        if sql.startswith("SELECT to_regclass"):
            return [{"present": self.ledger_table}], 0
        if sql.startswith("SELECT version, name, checksum FROM meta.schema_migration"):
            return [self.ledger[v] for v in sorted(self.ledger)], 0
        if sql.startswith("INSERT INTO meta.schema_migration"):
            self.ledger[params["v"]] = {
                "version": params["v"],
                "name": params["n"],
                "checksum": params["c"],
            }
            return [], 1
        if sql.startswith("DELETE FROM meta.schema_migration"):
            return [], 1 if self.ledger.pop(params["v"], None) else 0
        if sql.startswith("CREATE TABLE IF NOT EXISTS meta.schema_migration"):
            self.ledger_table = True
        if sql.startswith(("CREATE ROLE", "ALTER ROLE")):
            self.roles.add(sql.split('"')[1])
        if sql.startswith("DROP SCHEMA IF EXISTS meta"):
            self.ledger_table = False
        self.executed.append(sql)
        return [], 0

    def execute_statement(self, **kw: Any) -> dict[str, Any]:
        sql, params = kw["sql"], _params(kw)
        tx = kw.get("transactionId")
        if tx:
            if self.fail_on and self.fail_on in sql:
                raise ClientError("BadRequestException")
            self._tx[tx].append((sql, params))
            return {"numberOfRecordsUpdated": 0}
        rows, changed = self._run(sql, params)
        if "formatRecordsAs" in kw:
            return {"formattedRecords": json.dumps(rows)} if rows else {}
        return {"numberOfRecordsUpdated": changed}

    def begin_transaction(self, **kw: Any) -> dict[str, Any]:
        tx = "tx-" + str(len(self._tx) + 1)
        self._tx[tx] = []
        return {"transactionId": tx}

    def commit_transaction(self, **kw: Any) -> dict[str, Any]:
        for sql, params in self._tx.pop(kw["transactionId"]):
            self._run(sql, params)
        self.commits += 1
        return {}

    def rollback_transaction(self, **kw: Any) -> dict[str, Any]:
        self._tx.pop(kw["transactionId"])
        self.rollbacks += 1
        return {}


class FakeSecrets:
    """secret ARN -> {"username", "password"}; ARNs end with the user name."""

    def __init__(self, values: dict[str, dict[str, Any]]) -> None:
        self.values = values
        self.reads: list[str] = []

    def get_secret_value(self, SecretId: str) -> dict[str, Any]:
        self.reads.append(SecretId)
        return {"SecretString": json.dumps(self.values[SecretId])}


USERS = ("rqa_app", "rqa_etl", "rqa_kb", "rqa_logwriter", "rqa_readonly")


def user_secret_arn(user: str) -> str:
    return "arn:aws:secretsmanager:ap-northeast-2:111111111111:secret:" + user


def _password(user: str) -> str:
    return "Abc123" + user.replace("_", "") + "xyz9WXYZ"


def good_secrets() -> FakeSecrets:
    return FakeSecrets(
        {user_secret_arn(u): {"username": u, "password": _password(u)} for u in USERS}
    )


def event(request: str = "Create", **props: Any) -> dict[str, Any]:
    properties: dict[str, Any] = {
        "ServiceToken": "arn:aws:lambda:ap-northeast-2:111111111111:function:provider",
        "ClusterArn": CLUSTER,
        "MasterSecretArn": MASTER,
        "Database": "rqa",
        "UserSecrets": {u: user_secret_arn(u) for u in USERS},
        "MigrationsHash": "abc",
    }
    properties.update(props)
    return {
        "RequestType": request,
        "ResourceProperties": {k: v for k, v in properties.items() if v is not None},
    }

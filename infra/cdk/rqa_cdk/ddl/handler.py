"""AuroraDdl custom resource handler (13-infra-security-ops.md 3.3, Provider framework on_event).

Create / Update: wake Aurora (0 ACU) -> create or update the 5 DB users from their secrets ->
apply db/migrations not yet in the ledger. Delete: nothing (rollback SQL never runs automatically).

Resource properties (strings, set by rqa_cdk.constructs.aurora_ddl):
  ClusterArn · MasterSecretArn · Database · UserSecrets (JSON object user -> secret ARN) ·
  MigrationsHash (only there so the resource runs again when db/migrations changes).
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from rqa_cdk.ddl import migrate
from rqa_common.aurora import DataApi
from rqa_common.errors import UnavailableError

LOG = logging.getLogger("rqa.ddl")
LOG.setLevel(os.environ.get("RQA_LOG_LEVEL", "INFO"))
PHYSICAL_ID = "rqa-aurora-ddl"
# Waking from 0 ACU: 5 retries, 2 · 4 · 8 · 16 · 32 s (13-infra-security-ops.md 3.3).
WAKE_WAITS: tuple[float, ...] = (2.0, 4.0, 8.0, 16.0, 32.0)
REQUIRED = ("ClusterArn", "MasterSecretArn", "Database", "UserSecrets")


def migrations_dir() -> Path:
    """db/migrations in the bundle (Lambda: /var/task/db/migrations; locally the repository)."""
    root = os.environ.get("RQA_BUNDLE_ROOT")
    if root:
        return Path(root) / "db" / "migrations"
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "db" / "migrations"
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError("db/migrations not found next to the handler")


def _clients() -> tuple[Any, Any]:  # pragma: no cover - needs boto3 (in the Lambda runtime)
    import boto3

    return boto3.client("rds-data"), boto3.client("secretsmanager")


def read_credentials(sm: Any, user_secrets: Mapping[str, str]) -> dict[str, str]:
    """user -> password from Secrets Manager. The secret's username must match the key."""
    out: dict[str, str] = {}
    for user, arn in user_secrets.items():
        value = json.loads(sm.get_secret_value(SecretId=arn)["SecretString"])
        if value.get("username") != user:
            raise migrate.MigrationError("secret for " + user + " holds another username")
        password = value.get("password")
        if not isinstance(password, str):
            raise migrate.MigrationError("secret for " + user + " has no password")
        out[user] = password
    return out


def wake(db: DataApi, waits: Sequence[float], sleep: Callable[[float], None]) -> int:
    """SELECT 1 until Aurora answers. Returns the number of waits used."""
    for attempt in range(len(waits) + 1):
        try:
            db.query("SELECT 1 AS one")
            return attempt
        except UnavailableError:
            if attempt == len(waits):
                raise
            LOG.info(json.dumps({"event": "ddl_wake_wait", "wait_s": waits[attempt]}))
            sleep(waits[attempt])
    raise AssertionError("unreachable")  # pragma: no cover


def _properties(event: Mapping[str, Any]) -> dict[str, Any]:
    props = dict(event.get("ResourceProperties") or {})
    missing = [key for key in REQUIRED if not props.get(key)]
    if missing:
        raise migrate.MigrationError("missing resource properties: " + ", ".join(missing))
    users = props["UserSecrets"]
    if isinstance(users, str):
        users = json.loads(users)
    if not isinstance(users, dict) or not users:
        raise migrate.MigrationError("UserSecrets must be a non-empty object")
    props["UserSecrets"] = {str(k): str(v) for k, v in users.items()}
    return props


def on_event(
    event: Mapping[str, Any],
    context: Any = None,
    *,
    clients: tuple[Any, Any] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    folder: Path | None = None,
) -> dict[str, Any]:
    request = event.get("RequestType")
    physical = str(event.get("PhysicalResourceId") or PHYSICAL_ID)
    if request == "Delete":
        LOG.info(json.dumps({"event": "ddl_delete_noop"}))
        return {"PhysicalResourceId": physical}
    if request not in ("Create", "Update"):
        raise migrate.MigrationError("unknown RequestType: " + repr(request))
    props = _properties(event)
    rds, sm = clients if clients is not None else _clients()
    migrations = migrate.load_migrations(folder or migrations_dir())
    waker = DataApi(
        props["ClusterArn"],
        props["MasterSecretArn"],
        props["Database"],
        client=rds,
        resume_retries=0,
        sleep=sleep,
    )
    waits_used = wake(waker, WAKE_WAITS, sleep)
    db = DataApi(
        props["ClusterArn"], props["MasterSecretArn"], props["Database"], client=rds, sleep=sleep
    )
    users = migrate.ensure_users(db, read_credentials(sm, props["UserSecrets"]))
    result = migrate.apply(db, migrations)
    LOG.info(
        json.dumps(
            {
                "event": "ddl_done",
                "request": request,
                "wake_waits": waits_used,
                "users": users,
                "applied": result.applied,
                "skipped": result.skipped,
            }
        )
    )
    return {
        "PhysicalResourceId": PHYSICAL_ID,
        "Data": {
            "Applied": ",".join(map(str, result.applied)),
            "Skipped": ",".join(map(str, result.skipped)),
        },
    }

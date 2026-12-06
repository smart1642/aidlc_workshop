"""AuroraDdl on_event with fake clients (13-infra-security-ops.md 3.3)."""

from __future__ import annotations

import json
from typing import Any

import pytest
from cdk_fakes import USERS, FakeRdsData, FakeSecrets, event, good_secrets, user_secret_arn

from rqa_cdk.ddl import handler, migrate
from rqa_cdk.ddl.handler import migrations_dir
from rqa_cdk.ddl.migrate import load_migrations
from rqa_common.errors import UnavailableError

# every repo migration (1st phase 1~6 · 9, then the 2nd-phase additions such as Q08's 0040)
VERSIONS = [m.version for m in load_migrations(migrations_dir())]
ALL = ",".join(str(v) for v in VERSIONS)


def _run(
    evt: dict[str, Any], rds: FakeRdsData, sm: FakeSecrets
) -> tuple[dict[str, Any], list[float]]:
    waits: list[float] = []
    out = handler.on_event(evt, None, clients=(rds, sm), sleep=waits.append)
    return out, waits


def test_create_wakes_creates_users_and_applies() -> None:
    rds, sm = FakeRdsData(resuming=2), good_secrets()
    out, waits = _run(event(), rds, sm)
    assert out["PhysicalResourceId"] == "rqa-aurora-ddl"
    assert VERSIONS[:7] == [1, 2, 3, 4, 5, 6, 9]
    assert out["Data"] == {"Applied": ALL, "Skipped": ""}
    assert waits == [2.0, 4.0]
    assert rds.roles == set(USERS)
    assert sorted(sm.reads) == sorted(user_secret_arn(u) for u in USERS)
    assert sorted(rds.ledger) == VERSIONS


def test_update_skips_applied_and_accepts_json_string() -> None:
    rds, sm = FakeRdsData(), good_secrets()
    _run(event(), rds, sm)
    users = json.dumps({u: user_secret_arn(u) for u in USERS})
    out, waits = _run(event("Update", UserSecrets=users), rds, sm)
    assert out["Data"] == {"Applied": "", "Skipped": ALL}
    assert waits == []
    assert any(s.startswith('ALTER ROLE "rqa_app"') for s in rds.executed)


def test_delete_is_a_noop() -> None:
    rds, sm = FakeRdsData(), good_secrets()
    out, _ = _run({"RequestType": "Delete", "PhysicalResourceId": "rqa-aurora-ddl"}, rds, sm)
    assert out == {"PhysicalResourceId": "rqa-aurora-ddl"}
    assert rds.executed == []
    assert sm.reads == []


def test_wake_gives_up_after_five_waits() -> None:
    rds, sm = FakeRdsData(resuming=6), good_secrets()
    waits: list[float] = []
    with pytest.raises(UnavailableError):
        handler.on_event(event(), clients=(rds, sm), sleep=waits.append)
    assert waits == list(handler.WAKE_WAITS)
    assert rds.ledger == {}


@pytest.mark.parametrize(
    ("evt", "message"),
    [
        ({"RequestType": "Poke"}, "unknown RequestType"),
        (event(ClusterArn=None), "missing resource properties: ClusterArn"),
        (event(UserSecrets={}), "missing resource properties: UserSecrets"),
        (event(UserSecrets="[1]"), "non-empty object"),
    ],
)
def test_bad_events(evt: dict[str, Any], message: str) -> None:
    rds, sm = FakeRdsData(), good_secrets()
    with pytest.raises(migrate.MigrationError, match=message):
        handler.on_event(evt, clients=(rds, sm), sleep=lambda _s: None)
    assert rds.executed == []


def test_secret_with_other_username_or_no_password() -> None:
    sm = good_secrets()
    sm.values[user_secret_arn("rqa_kb")]["username"] = "rqa_app"
    with pytest.raises(migrate.MigrationError, match="another username"):
        handler.on_event(event(), clients=(FakeRdsData(), sm), sleep=lambda _s: None)
    sm = good_secrets()
    del sm.values[user_secret_arn("rqa_kb")]["password"]
    with pytest.raises(migrate.MigrationError, match="no password"):
        handler.on_event(event(), clients=(FakeRdsData(), sm), sleep=lambda _s: None)


def test_bad_password_is_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    sm = good_secrets()
    sm.values[user_secret_arn("rqa_kb")]["password"] = "p'; DROP ROLE x; --aaaaaaaa"
    rds = FakeRdsData()
    with pytest.raises(migrate.MigrationError, match="outside") as info:
        handler.on_event(event(), clients=(rds, sm), sleep=lambda _s: None)
    assert "DROP ROLE" not in str(info.value)
    assert "DROP ROLE" not in caplog.text
    assert not any("rqa_kb" in s for s in rds.executed)


def test_migrations_dir_from_bundle_root(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(tmp_path))
    assert handler.migrations_dir() == tmp_path / "db" / "migrations"

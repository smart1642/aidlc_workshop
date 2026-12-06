"""Ctx: context parsing, account guard, phase presets, layers and features (13 1.2 · 2)."""

from __future__ import annotations

from typing import Any

import pytest
from conftest import ACCOUNT, GITHUB_REPO, OTHER_ACCOUNT

from rqa_cdk.config import (
    PHASE_FEATURES,
    PHASE_LAYERS,
    ContextError,
    Ctx,
    check_snapshot_key,
)


def ctx(**raw: Any) -> Ctx:
    return Ctx.from_mapping(
        {"account": ACCOUNT, "allowed_accounts": ACCOUNT, "github_repo": GITHUB_REPO, **raw}
    )


def test_defaults_are_phase_2_dev_in_seoul() -> None:
    # Q01 (the first Q card) raised the phase default to 2 (14-delivery-plan.md 3.3)
    c = ctx()
    assert c.region == "ap-northeast-2"
    assert c.availability_zones == ("ap-northeast-2a", "ap-northeast-2c")
    assert (c.env, c.profile, c.phase, c.nag_level) == ("dev", "dev", 2, "warn")
    assert c.layers == PHASE_LAYERS[2]
    assert c.features == PHASE_FEATURES[2]
    assert (c.aurora_min_acu, c.aurora_max_acu, c.aurora_auto_pause_seconds) == (0.0, 4.0, 300)
    assert c.on("aurora")
    assert c.on("obs")
    assert c.feature("ddl")
    assert c.feature("gateway")
    assert not c.prodlike
    assert not c.key_retained
    assert (c.map_concurrency, c.collector_contact) == (5, "")


def test_phase_1_is_still_selectable() -> None:
    c = ctx(phase="1")
    assert c.layers == PHASE_LAYERS[1]
    assert c.features == PHASE_FEATURES[1]
    assert not c.on("obs")
    assert not c.feature("gateway")


def test_comma_lists_and_typed_strings() -> None:
    c = ctx(
        allowed_accounts=ACCOUNT + "," + OTHER_ACCOUNT,
        phase="2",
        github_repo=GITHUB_REPO,
        aurora_min_acu="0.5",
        aurora_final_snapshot="true",
    )
    assert c.allowed_accounts == (ACCOUNT, OTHER_ACCOUNT)
    assert c.phase == 2
    assert c.on("obs")
    assert c.feature("gateway")
    assert c.aurora_min_acu == 0.5
    assert c.key_retained


@pytest.mark.parametrize(
    "raw",
    [
        {"account": None},
        {"account": "12345"},
        {"account": "11111111111a"},
        {"allowed_accounts": ""},
        {"allowed_accounts": "111,222"},
        {"region": "seoul"},
        {"env": "test"},
        {"profile": "prod"},
        {"phase": "3"},
        {"phase": "one"},
        {"vector": "opensearch"},
        {"aurora_min_acu": "-1"},
        {"aurora_max_acu": "0.5"},
        {"aurora_min_acu": "0.3"},
        {"aurora_auto_pause_seconds": "60"},
        {"aurora_final_snapshot": "maybe"},
        {"log_retention_days": "10"},
        {"s3_noncurrent_days": "0"},
        {"aurora_engine_version": "16"},
        {"nag_level": "off"},
        {"map_concurrency": "0"},
        {"map_concurrency": "41"},
        {"collector_contact": "a\nb"},
        {"collector_contact": "x (y)"},
        {"collector_contact": "x" * 201},
        {"harness_timeout_seconds": "901"},
        {"harness_timeout_seconds": "30"},
        {"harness_max_iterations": "0"},
        {"harness_max_iterations": "101"},
        {"alarm_email": "not-an-address"},
        {"alarm_email": "a@b.example,c@d.example"},
        {"s3_export_expire_days": "0"},
        {"s3_export_expire_days": "366"},
    ],
)
def test_bad_values_fail(raw: dict[str, Any]) -> None:
    base = {"account": ACCOUNT, "allowed_accounts": ACCOUNT, "github_repo": GITHUB_REPO}
    base.update(raw)
    with pytest.raises(ContextError):
        Ctx.from_mapping({k: v for k, v in base.items() if v is not None})


def test_account_outside_allowed_accounts_fails() -> None:
    c = ctx(allowed_accounts=OTHER_ACCOUNT)
    with pytest.raises(ContextError, match="allowed_accounts"):
        c.assert_allowed_account()
    ctx().assert_allowed_account()  # inside: no error


def test_features_plus_minus_syntax() -> None:
    # Rule 2: `+x` adds, `-x` removes, no sign means `+`.
    c = ctx(features="+harness,-spa,pretoken_lambda", layers="base,aurora,kb,agent,web,harness")
    assert c.feature("harness")
    assert c.feature("pretoken_lambda")
    assert not c.feature("spa")


@pytest.mark.parametrize(
    "raw",
    [{"layers": "base,network"}, {"features": "+prompt_mgmt"}, {"features": "-boundary_bootstrap"}],
)
def test_unknown_names_fail(raw: dict[str, Any]) -> None:
    # Rule 3 (prompt_mgmt is not used, D-060).
    with pytest.raises(ContextError, match="unknown"):
        ctx(**raw)


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"features": "-ddl"}, "kb_main"),
        ({"phase": "1", "features": "+policy"}, "policy"),
        ({"phase": "2", "features": "-tool_lambdas"}, "gateway"),
        ({"features": "+scheduler,-collect_sfn"}, "scheduler"),
        ({"features": "+glue_split,-glue_load"}, "glue_split"),
        ({"layers": "base,kb"}, "aurora"),
        ({"layers": "aurora"}, "base"),
        ({"layers": "base,aurora,kb,ingest,harness"}, "agent"),  # Q05: the Harness is in RqaAgent
    ],
)
def test_dependencies_fail(raw: dict[str, Any], message: str) -> None:
    # Rule 4 and the layer rules.
    with pytest.raises(ContextError, match=message):
        ctx(**raw)


def test_feature_needs_its_layer() -> None:
    # Rule 1: feature on but its layer off -> resource not made (and not a dependency error).
    c = ctx(layers="base")
    assert "ddl" in c.features
    assert not c.feature("ddl")
    assert not c.on("aurora")
    with pytest.raises(ContextError):
        c.on("nope")
    with pytest.raises(ContextError):
        c.feature("nope")


def test_final_snapshot_needs_retained_key() -> None:
    check_snapshot_key(final_snapshot=True, key_retained=True)
    check_snapshot_key(final_snapshot=False, key_retained=False)
    with pytest.raises(ContextError, match="RETAIN"):
        check_snapshot_key(final_snapshot=True, key_retained=False)


def test_from_node_reads_app_context() -> None:
    from aws_cdk import App

    app = App(
        context={
            "account": ACCOUNT,
            "allowed_accounts": ACCOUNT,
            "github_repo": GITHUB_REPO,
            "env": "stg",
        }
    )
    assert Ctx.from_node(app.node).env == "stg"
    with pytest.raises(ContextError, match="account"):
        Ctx.from_node(App().node)


def test_q18_keys_default_and_read() -> None:
    base = {"account": ACCOUNT, "allowed_accounts": ACCOUNT, "github_repo": GITHUB_REPO}
    c = Ctx.from_mapping(base)
    assert c.alarm_email == ""
    assert c.s3_export_expire_days == 30
    c = Ctx.from_mapping({**base, "alarm_email": " ops@example.com ", "s3_export_expire_days": "7"})
    assert c.alarm_email == "ops@example.com"
    assert c.s3_export_expire_days == 7


def test_harness_is_off_until_turned_on() -> None:
    # 13 2.2: layer harness and feature harness are one switch; off in both phases (H-42).
    assert not ctx().feature("harness")
    assert not ctx(features="+harness").feature("harness")  # layer still off
    on = ctx(layers="base,aurora,kb,agent,ingest,web,obs,harness", features="+harness")
    assert on.feature("harness")
    assert (on.harness_timeout_seconds, on.harness_max_iterations) == (600, 30)
    assert ctx(harness_timeout_seconds="900").harness_timeout_seconds == 900

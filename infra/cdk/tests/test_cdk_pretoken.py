"""Pre token generation trigger (Q13, feature pretoken_lambda, off by default): the rqa_role
claim from the strongest group, and the User Pool trigger when the feature is on."""

from __future__ import annotations

import json
from typing import Any

import pytest

from rqa_cdk import naming
from rqa_cdk.pretoken import handler as H


def _event(groups: Any) -> dict[str, Any]:
    return {
        "version": "2",
        "triggerSource": "TokenGeneration_Authentication",
        "request": {"groupConfiguration": {"groupsToOverride": groups}, "scopes": ["openid"]},
        "response": {"claimsAndScopeOverrideDetails": None},
    }


@pytest.mark.parametrize(
    ("groups", "role"),
    [
        (["user"], "user"),
        (["user", "reviewer"], "reviewer"),
        (["reviewer", "dev", "user"], "dev"),
        (["dev", "admin"], "admin"),
        (["someone-else", "user"], "user"),
    ],
)
def test_strongest_group_becomes_rqa_role(groups: list[str], role: str) -> None:
    out = H.handler(_event(groups))
    details = out["response"]["claimsAndScopeOverrideDetails"]
    assert details["accessTokenGeneration"]["claimsToAddOrOverride"] == {"rqa_role": role}
    assert details["idTokenGeneration"]["claimsToAddOrOverride"] == {"rqa_role": role}


@pytest.mark.parametrize("groups", [[], None, "admin", ["guest"], [1, None]])
def test_no_rqa_group_no_claim(groups: Any) -> None:
    out = H.handler(_event(groups))
    assert out["response"]["claimsAndScopeOverrideDetails"] is None


def test_odd_events_pass_through() -> None:
    assert H.handler({}) == {}
    assert H.handler({"request": "x"}) == {"request": "x"}


def test_role_order_is_the_group_precedence() -> None:
    assert naming.COGNITO_GROUPS == H.ROLE_ORDER


def test_feature_off_by_default_and_on_adds_the_trigger(dev: Any, synth: Any) -> None:
    assert "LambdaConfig" not in _pool(dev)
    on = synth(features="+pretoken_lambda")
    config = _pool(on)["LambdaConfig"]
    assert config["PreTokenGenerationConfig"]["LambdaVersion"] == "V2_0"
    fns = [
        r["Properties"]
        for r in on.resources("RqaData", "AWS::Lambda::Function").values()
        if r["Properties"].get("FunctionName") == naming.PRETOKEN_FUNCTION
    ]
    assert len(fns) == 1
    assert fns[0]["Handler"] == "rqa_cdk.pretoken.handler.handler"
    perms = on.resources("RqaData", "AWS::Lambda::Permission").values()
    assert any("cognito-idp" in json.dumps(p["Properties"]["Principal"]) for p in perms)


def _pool(s: Any) -> dict[str, Any]:
    (pool,) = s.resources("RqaData", "AWS::Cognito::UserPool").values()
    return dict(pool["Properties"])

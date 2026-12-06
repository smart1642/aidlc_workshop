"""CognitoCallback handler (13-infra-security-ops.md 3.6): every writable attribute sent back,
the URL added / replaced / removed, a gone client tolerated on Delete. No AWS (fake client)."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest

from rqa_cdk.constructs.cognito_callback import build_bundle
from rqa_cdk.webcfg import handler

URL = "https://d111111abcdef8.cloudfront.net/"
OLD = "https://d222222abcdef8.cloudfront.net/"
LOCAL = "http://localhost:5173/"


class NotFound(Exception):
    def __init__(self) -> None:
        super().__init__("gone")
        self.response = {"Error": {"Code": "ResourceNotFoundException"}}


class FakeCognito:
    def __init__(self, described: dict[str, Any] | None = None, fail: Exception | None = None):
        self.described = described or {
            "UserPoolId": "pool",
            "ClientId": "client",
            "ClientName": "rqa-spa",
            "ClientSecret": "never-sent-back",
            "CreationDate": "2026-01-01",
            "LastModifiedDate": "2026-01-02",
            "AccessTokenValidity": 30,
            "IdTokenValidity": 30,
            "RefreshTokenValidity": 8,
            "TokenValidityUnits": {
                "AccessToken": "minutes",
                "IdToken": "minutes",
                "RefreshToken": "hours",
            },
            "AllowedOAuthFlows": ["code"],
            "AllowedOAuthScopes": ["openid", "email"],
            "AllowedOAuthFlowsUserPoolClient": True,
            "CallbackURLs": [LOCAL],
            "LogoutURLs": [LOCAL],
            "SupportedIdentityProviders": ["COGNITO"],
            "PreventUserExistenceErrors": "ENABLED",
            "EnableTokenRevocation": True,
        }
        self.fail = fail
        self.updates: list[dict[str, Any]] = []

    def describe_user_pool_client(self, UserPoolId: str, ClientId: str) -> dict[str, Any]:
        if self.fail:
            raise self.fail
        return {"UserPoolClient": copy.deepcopy(self.described)}

    def update_user_pool_client(self, **kwargs: Any) -> None:
        self.updates.append(kwargs)


def event(kind: str, url: str = URL, old: str | None = None) -> dict[str, Any]:
    e: dict[str, Any] = {
        "RequestType": kind,
        "ResourceProperties": {
            "UserPoolId": "pool",
            "ClientId": "client",
            "Url": url,
            "ConfigHash": "h",
        },
    }
    if old:
        e["OldResourceProperties"] = {**e["ResourceProperties"], "Url": old}
    return e


def test_create_adds_url_and_resends_every_attribute() -> None:
    cognito = FakeCognito()
    out = handler.on_event(event("Create"), client=cognito)
    assert out == {"PhysicalResourceId": handler.PHYSICAL_ID, "Data": {"Url": URL}}
    (sent,) = cognito.updates
    assert sent["CallbackURLs"] == [LOCAL, URL]
    assert sent["LogoutURLs"] == [LOCAL, URL]
    for key in (
        "ClientName",
        "TokenValidityUnits",
        "AllowedOAuthFlows",
        "AllowedOAuthScopes",
        "EnableTokenRevocation",
        "PreventUserExistenceErrors",
    ):
        assert sent[key] == cognito.described[key]
    assert "ClientSecret" not in sent
    assert "CreationDate" not in sent


def test_create_twice_does_not_duplicate() -> None:
    cognito = FakeCognito()
    cognito.described["CallbackURLs"] = [LOCAL, URL]
    handler.on_event(event("Create"), client=cognito)
    assert cognito.updates[0]["CallbackURLs"] == [LOCAL, URL]


def test_update_replaces_the_old_url() -> None:
    cognito = FakeCognito()
    cognito.described["CallbackURLs"] = [LOCAL, OLD]
    cognito.described["DefaultRedirectURI"] = OLD
    handler.on_event(event("Update", old=OLD), client=cognito)
    sent = cognito.updates[0]
    assert sent["CallbackURLs"] == [LOCAL, URL]
    assert "DefaultRedirectURI" not in sent


def test_delete_removes_only_the_url_and_tolerates_a_gone_client() -> None:
    cognito = FakeCognito()
    cognito.described["CallbackURLs"] = [LOCAL, URL]
    handler.on_event(event("Delete"), client=cognito)
    assert cognito.updates[0]["CallbackURLs"] == [LOCAL]
    gone = FakeCognito(fail=NotFound())
    assert (
        handler.on_event(event("Delete"), client=gone)["PhysicalResourceId"] == handler.PHYSICAL_ID
    )
    with pytest.raises(RuntimeError):
        handler.on_event(event("Delete"), client=FakeCognito(fail=RuntimeError("denied")))


@pytest.mark.parametrize(
    "bad",
    [
        {"RequestType": "Create", "ResourceProperties": {"UserPoolId": "p", "ClientId": "c"}},
        event("Create", url="http://x/"),
        event("Create", url="https://x"),
        event("Move"),
    ],
)
def test_bad_events(bad: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match=r"missing|Url|RequestType"):
        handler.on_event(bad, client=FakeCognito())


def test_bundle_has_the_handler_only(tmp_path: Path) -> None:
    out = build_bundle(tmp_path / "web-cfg")
    files = sorted(p.relative_to(out).as_posix() for p in out.rglob("*.py"))
    assert files == [
        "rqa_cdk/__init__.py",
        "rqa_cdk/webcfg/__init__.py",
        "rqa_cdk/webcfg/handler.py",
    ]
    build_bundle(tmp_path / "web-cfg")  # rebuilds over an existing folder

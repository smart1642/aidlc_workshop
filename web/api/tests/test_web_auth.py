"""Auth (11-web.md 5 · 14): token checks, roles from `rqa_role` then `cognito:groups`, 403,
`/api/auth/me` with `collected_at`, local fake mode only with `RQA_ENV=local`, JWKS cache."""

from __future__ import annotations

import json
import time
from typing import Any

import httpx
import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from web_helpers import Env, GsiRegistry

from rqa_common.errors import ConfigError, UnavailableError
from rqa_web.auth import (
    FakeKeys,
    JwksKeys,
    Principal,
    TokenVerifier,
    check_auth_mode,
    issuer_url,
    require_role,
    role_of,
)
from rqa_web.deps import build_deps
from rqa_web.errors import WebError, install_handlers
from rqa_web.main import create_app
from rqa_web.services.registry import CollectedAt, collected_at, kst_date


@pytest.mark.parametrize(
    ("claims", "role"),
    [
        ({}, "user"),
        ({"cognito:groups": ["reviewer"]}, "reviewer"),
        ({"cognito:groups": ["user", "admin", "dev"]}, "admin"),
        ({"cognito:groups": ["dev", "reviewer"]}, "dev"),
        ({"cognito:groups": ["unknown", "reviewer"]}, "reviewer"),
        ({"cognito:groups": ["unknown"]}, "user"),
        ({"cognito:groups": "reviewer"}, "reviewer"),
        ({"cognito:groups": 5}, "user"),
        ({"rqa_role": "dev", "cognito:groups": ["admin"]}, "dev"),
        ({"rqa_role": "boss", "cognito:groups": ["reviewer"]}, "reviewer"),
    ],
)
def test_role_of(claims: dict[str, Any], role: str) -> None:
    assert role_of(claims) == role


def _app(min_role: str) -> TestClient:
    env = Env()
    app = FastAPI()
    app.state.deps = env.deps
    install_handlers(app)

    @app.get("/x")
    def x(principal: Principal = Depends(require_role(min_role))) -> dict[str, str]:  # noqa: B008
        return {"sub": principal.sub, "role": principal.role}

    client = TestClient(app)
    client.keys = env.keys  # type: ignore[attr-defined]
    return client


@pytest.mark.parametrize(
    ("groups", "min_role", "status"),
    [
        (("user",), "user", 200),
        (("user",), "reviewer", 403),
        (("dev",), "reviewer", 200),
        (("admin",), "admin", 200),
        (("dev",), "admin", 403),
        ((), "user", 200),
    ],
)
def test_require_role_rank(groups: tuple[str, ...], min_role: str, status: int) -> None:
    client = _app(min_role)
    token = client.keys.issue("s1", groups)  # type: ignore[attr-defined]
    r = client.get("/x", headers={"X-Auth-Token": token})
    assert r.status_code == status
    if status == 403:
        assert r.json()["error"] == {
            "code": "FORBIDDEN",
            "message": "권한이 없어요.",
            "detail": "role",
        }


def test_require_role_rejects_unknown_role_name() -> None:
    with pytest.raises(ValueError, match="unknown role"):
        require_role("owner")


def test_verifier_checks_signature_expiry_issuer_use_and_client() -> None:
    keys = FakeKeys()
    other = FakeKeys()
    v = TokenVerifier(issuer=keys.issuer, client_id=keys.client_id, keys=keys)
    assert v.verify(keys.issue("s1"))["sub"] == "s1"
    bad = [
        other.issue("s1"),  # signed by another key (same kid)
        keys.issue("s1", now=time.time() - 7200),  # expired
        keys.issue("s1", extra={"token_use": "id"}),
        keys.issue("s1", extra={"client_id": "someone-else"}),
        keys.issue("s1", extra={"iss": "https://evil.example"}),
        keys.issue("", extra={}),
        "not-a-jwt",
        jwt.encode({"sub": "s1"}, "s" * 40, algorithm="HS256", headers={"kid": "rqa-local-key"}),
        jwt.encode({"sub": "s1"}, "s" * 40, algorithm="HS256"),
    ]
    for token in bad:
        with pytest.raises(WebError) as e:
            v.verify(token)
        assert e.value.status == 401


def test_verifier_requires_kid_known_to_the_key_source() -> None:
    keys = FakeKeys()
    v = TokenVerifier(issuer=keys.issuer, client_id=keys.client_id, keys=keys)
    token = jwt.encode({"sub": "s"}, keys._private, algorithm="RS256", headers={"kid": "other"})
    with pytest.raises(WebError):
        v.verify(token)


def test_me_returns_identity_role_and_collected_at() -> None:
    registry = GsiRegistry(
        [
            {
                "PK": "RUN",
                "SK": "LATEST_INGEST",
                "run_id": "ingest-2026-12-05",
                "manifest_run_id": "collect-2026-12-05",
            },
            {"PK": "RUN#collect-2026-12-05", "SK": "META", "finished_at": "2026-12-05T16:30:00Z"},
        ]
    )
    env = Env(registry=registry)
    r = env.client(sub="abc", groups=("reviewer", "user")).get("/api/auth/me")
    assert r.status_code == 200
    assert r.json() == {
        "sub": "abc",
        "username": "abc",
        "groups": ["reviewer", "user"],
        "rqa_role": "reviewer",
        "collected_at": "2026-12-06",  # 16:30Z is the next day in Seoul
    }
    assert env.anonymous().get("/api/auth/me").status_code == 401


def test_collected_at_none_cases_and_cache() -> None:
    assert collected_at(GsiRegistry()) is None
    assert (
        collected_at(GsiRegistry([{"PK": "RUN", "SK": "LATEST_INGEST", "manifest_run_id": "c"}]))
        is None
    )
    assert kst_date("nope") is None
    assert kst_date("2026-12-05T10:00:00") == "2026-12-05"
    registry = GsiRegistry(
        [
            {"PK": "RUN", "SK": "LATEST_INGEST", "manifest_run_id": "c"},
            {"PK": "RUN#c", "SK": "META", "finished_at": "2026-01-02T00:00:00+09:00"},
        ]
    )
    now = [0.0]
    cache = CollectedAt(lambda: registry, ttl_s=60, clock=lambda: now[0])
    assert cache.get() == "2026-01-02"
    gets = registry.gets
    now[0] = 30
    assert cache.get() == "2026-01-02"
    assert registry.gets == gets
    now[0] = 61
    cache.get()
    assert registry.gets == gets + 2


def test_collected_at_failure_is_none_and_not_cached() -> None:
    calls = []

    def broken() -> Any:
        calls.append(1)
        raise UnavailableError("dynamodb down")

    cache = CollectedAt(broken)
    assert cache.get() is None
    assert cache.get() is None
    assert len(calls) == 2


@pytest.mark.parametrize(
    ("environ", "fake"),
    [({}, False), ({"RQA_AUTH_MODE": "fake", "RQA_ENV": "local"}, True)],
)
def test_auth_mode_allowed(environ: dict[str, str], fake: bool) -> None:
    assert check_auth_mode(environ) is fake


@pytest.mark.parametrize(
    "environ",
    [
        {"RQA_AUTH_MODE": "fake", "RQA_ENV": "dev"},
        {"RQA_AUTH_MODE": "fake"},
        {"RQA_AUTH_MODE": "off", "RQA_ENV": "local"},
    ],
)
def test_auth_mode_fake_outside_local_stops_the_app(environ: dict[str, str]) -> None:
    with pytest.raises(ConfigError):
        create_app(environ=environ)


def test_dev_token_route_only_in_fake_mode() -> None:
    fake = TestClient(
        create_app({"RQA_ENV": "local", "RQA_AUTH_MODE": "fake", "RQA_RUNTIME_PROFILE": "fake"})
    )
    r = fake.get("/api/dev/token", params={"sub": "me", "groups": "reviewer"})
    assert r.status_code == 200
    me = fake.get("/api/auth/me", headers={"X-Auth-Token": r.json()["access_token"]}).json()
    assert (me["sub"], me["rqa_role"], me["collected_at"]) == ("me", "reviewer", None)
    assert fake.get("/api/dev/token", params={"groups": "root"}).status_code == 400
    assert "/api/dev/token" not in json.dumps(fake.get("/api/openapi.json").json())
    real = TestClient(create_app({"RQA_ENV": "dev"}))
    assert real.get("/api/dev/token").status_code == 404


def test_missing_cognito_settings_is_500_config_error() -> None:
    client = TestClient(create_app({"RQA_ENV": "dev"}))
    r = client.get("/api/auth/me", headers={"X-Auth-Token": "x.y.z"})
    assert r.status_code == 500
    assert r.json()["error"] == {
        "code": "CONFIG_ERROR",
        "message": "서버 설정을 확인해야 해요.",
        "detail": "RQA_REGION",
    }


def test_aws_mode_builds_the_cognito_verifier() -> None:
    deps = build_deps(
        {
            "RQA_ENV": "dev",
            "RQA_REGION": "ap-northeast-2",
            "RQA_COGNITO_USER_POOL_ID": "ap-northeast-2_EXAMPLE",
            "RQA_COGNITO_CLIENT_ID": "exampleclientid",
        }
    )
    v = deps.verifier()
    assert v.issuer == issuer_url("ap-northeast-2", "ap-northeast-2_EXAMPLE")
    assert v.client_id == "exampleclientid"
    assert isinstance(v.keys, JwksKeys)
    assert v.keys.url.endswith("/ap-northeast-2_EXAMPLE/.well-known/jwks.json")
    assert deps.fake_keys is None


def _jwks(keys: FakeKeys) -> dict[str, Any]:
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(keys.key_for("rqa-local-key")))
    jwk.update({"kid": "rqa-local-key", "alg": "RS256", "use": "sig"})
    return {"keys": [jwk]}


def test_jwks_keys_fetch_cache_and_refresh() -> None:
    keys = FakeKeys()
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(200, json=_jwks(keys))

    now = [0.0]
    jwks = JwksKeys(
        "https://example.invalid/jwks.json",
        ttl_s=100,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        clock=lambda: now[0],
    )
    v = TokenVerifier(issuer=keys.issuer, client_id=keys.client_id, keys=jwks)
    assert v.verify(keys.issue("s1"))["sub"] == "s1"
    v.verify(keys.issue("s2"))
    assert len(calls) == 1
    now[0] = 101
    v.verify(keys.issue("s3"))
    assert len(calls) == 2
    with pytest.raises(KeyError):
        jwks.key_for("unknown")  # refreshes once more, still unknown
    assert len(calls) == 3


def test_jwks_unreadable_is_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="down")

    jwks = JwksKeys(
        "https://example.invalid/jwks.json",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(UnavailableError):
        jwks.key_for("k")

"""What the routers need, built once per process from the environment (03-architecture.md 4.3).

`build_deps(environ)`:

- auth: `RQA_AUTH_MODE=fake` (only with `RQA_ENV=local`) -> `FakeKeys`; otherwise the Cognito
  JWKS of `RQA_REGION` + `RQA_COGNITO_USER_POOL_ID`, client `RQA_COGNITO_CLIENT_ID`. Missing
  values are not an error at start: a request that needs them gets 500 CONFIG_ERROR (the key
  name in `detail`), so `/api/health` always answers.
- Runtime: `RQA_RUNTIME_PROFILE=fake` -> `FakeRuntime`, else `HttpRuntime` on `RQA_RUNTIME_ARN`.
- registry / Aurora: built on first use (boto3 only then). Fake profile: an empty registry and
  the fixture clauses. AWS: `DynamoRegistry` and the Data API with `rqa/aurora-app`.
- models (Q15 admin view): `ModelStore` over SSM `/rqa/models/*`; fake profile: the deploy values.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from rqa_common.adapters.fake import FakeRegistry
from rqa_common.config import Settings, Thresholds, thresholds
from rqa_common.errors import ConfigError
from rqa_common.models import ModelStore
from rqa_common.ports import Registry, Sql
from rqa_web.auth import FakeKeys, JwksKeys, TokenVerifier, check_auth_mode, issuer_url
from rqa_web.services.admin import FakeSsm
from rqa_web.services.aurora import FixtureClauseSql
from rqa_web.services.registry import CollectedAt
from rqa_web.services.runtime import FakeRuntime, HttpRuntime, RuntimeClient, Timeouts

PROFILE_FAKE = "fake"


def _need(cfg: Settings, name: str) -> str:
    """A setting the request needs; missing -> ConfigError with the variable name."""
    value = cfg.get(name)
    if not value:
        var = type(cfg).__dict__[name].var
        raise ConfigError("missing " + var, hint=var)
    return value


@dataclass
class WebDeps:
    verifier: Callable[[], TokenVerifier]
    runtime: Callable[[], RuntimeClient]
    registry: Callable[[], Registry]
    sql: Callable[[], Sql]
    limits: Thresholds
    models: Callable[[], ModelStore] = field(default=lambda: ModelStore(ssm_client=FakeSsm()))
    fake_keys: FakeKeys | None = None
    git_sha: str = "unknown"
    collected: CollectedAt = field(init=False)

    def __post_init__(self) -> None:
        self.collected = CollectedAt(
            self.registry, ttl_s=float(self.limits["web.collected_at_cache_s"])
        )

    def ping_interval_s(self) -> float:
        return float(self.limits["web.ping_interval_s"])

    def total_s(self) -> float:
        return float(self.limits["web.runtime_total_timeout_s"])

    def daily_limit(self) -> int:
        """Q18: `POST /api/chat` per `sub` per Seoul day (D-057)."""
        return int(self.limits["web.daily_requests_per_sub"])


def timeouts(limits: Thresholds) -> Timeouts:
    return Timeouts(
        connect_s=float(limits["web.runtime_connect_timeout_s"]),
        read_s=float(limits["web.runtime_read_timeout_s"]),
        total_s=float(limits["web.runtime_total_timeout_s"]),
    )


def _aws_registry() -> Registry:  # pragma: no cover - boto3 / AWS only
    from rqa_common.adapters.dynamodb import DynamoRegistry

    return DynamoRegistry()


def _aws_sql(cfg: Settings) -> Sql:  # pragma: no cover - boto3 / AWS only
    from rqa_common.aurora import DataApi

    return DataApi(
        _need(cfg, "aurora_cluster_arn"),
        _need(cfg, "aurora_secret_arn"),
        cfg.get("aurora_database") or "rqa",
    )


def build_deps(environ: Mapping[str, str]) -> WebDeps:
    cfg = Settings(environ)
    limits = thresholds(environ)
    fake_auth = check_auth_mode(environ)
    fake_profile = cfg.get("runtime_profile") == PROFILE_FAKE
    keys = FakeKeys() if fake_auth else None

    def verifier() -> TokenVerifier:
        if keys is not None:
            return TokenVerifier(issuer=keys.issuer, client_id=keys.client_id, keys=keys)
        issuer = issuer_url(_need(cfg, "region"), _need(cfg, "cognito_user_pool_id"))
        jwks = JwksKeys(issuer + "/.well-known/jwks.json", ttl_s=float(limits["web.jwks_cache_s"]))
        return TokenVerifier(issuer=issuer, client_id=_need(cfg, "cognito_client_id"), keys=jwks)

    def runtime() -> RuntimeClient:
        if fake_profile:
            return FakeRuntime()
        return HttpRuntime(
            region=_need(cfg, "region"),
            runtime_arn=_need(cfg, "runtime_arn"),
            timeouts=timeouts(limits),
        )

    def registry() -> Registry:
        return FakeRegistry() if fake_profile else _aws_registry()

    def sql() -> Sql:
        return FixtureClauseSql() if fake_profile else _aws_sql(cfg)

    def model_store() -> ModelStore:  # Q15 admin view: SSM /rqa/models/* (fake: deploy values)
        return ModelStore(ssm_client=FakeSsm()) if fake_profile else ModelStore()

    return WebDeps(
        verifier=_cached(verifier),
        runtime=_cached(runtime),
        registry=_cached(registry),
        sql=_cached(sql),
        limits=limits,
        models=_cached(model_store),
        fake_keys=keys,
        git_sha=cfg.get("git_sha") or "unknown",
    )


def _cached(factory: Callable[[], Any]) -> Callable[[], Any]:
    """Build once on success; a ConfigError is raised again on the next call (not cached)."""
    return functools.cache(factory)

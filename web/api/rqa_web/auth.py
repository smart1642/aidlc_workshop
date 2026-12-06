"""Who is calling and what they may do: the only place of user identity and roles in the web API
(11-web.md 5, 05-contracts.md 9.3, AGENTS.md 2, GR-33 · D-096).

- `TokenVerifier.verify`: `X-Auth-Token` (Cognito access token) -> claims. JWKS signature (RS256,
  keys cached), expiry, issuer, `token_use = access`, `client_id` = the SPA client. No `aud`
  check (access tokens have none). Any failure is 401 FORBIDDEN `unauthorized`.
- `role_of`: `rqa_role` claim if it is a known role, else the highest known `cognito:groups`
  value, else `user`. Unknown values are ignored. Rank: admin > dev > reviewer > user.
- `require_role(min_role)`: FastAPI dependency -> `Principal` or 401 / 403 `role`.
- `sub` comes from the verified token only, never from a body or another header.
- Local auth (D-096): `RQA_AUTH_MODE=fake` only with `RQA_ENV=local` (else ConfigError at start).
  `FakeKeys` makes an RSA key in memory (never written to a file) and the same verification code
  runs on its JWKS; `GET /api/dev/token` (routers/auth.py) exists only in that mode.
"""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Request

from rqa_common.errors import ConfigError, UnavailableError
from rqa_web.errors import role_denied, unauthorized

TOKEN_HEADER = "X-Auth-Token"  # noqa: S105 - a header name
ROLES: tuple[str, ...] = ("user", "reviewer", "dev", "admin")  # lowest first
DEFAULT_ROLE = "user"
ALGORITHMS = ["RS256"]
AUTH_MODE_FAKE = "fake"
ENV_LOCAL = "local"
FAKE_ISSUER = "https://cognito-idp.local.invalid/rqa-local"
FAKE_CLIENT_ID = "rqa-spa-local"
FAKE_KID = "rqa-local-key"
FAKE_TOKEN_TTL_S = 1800
JWKS_TIMEOUT_S = 5.0


def issuer_url(region: str, user_pool_id: str) -> str:
    return "https://cognito-idp." + region + ".amazonaws.com/" + user_pool_id


def check_auth_mode(environ: Mapping[str, str]) -> bool:
    """True for the local fake mode. `fake` outside `RQA_ENV=local` or any other value stops
    the app at start (11-web.md 5)."""
    mode = environ.get("RQA_AUTH_MODE") or ""
    if not mode:
        return False
    if mode != AUTH_MODE_FAKE:
        raise ConfigError("RQA_AUTH_MODE accepts only `fake`", hint="RQA_AUTH_MODE")
    if environ.get("RQA_ENV") != ENV_LOCAL:
        raise ConfigError("RQA_AUTH_MODE=fake needs RQA_ENV=local", hint="RQA_AUTH_MODE")
    return True


def role_rank(role: str) -> int:
    return ROLES.index(role)


def role_of(claims: Mapping[str, Any]) -> str:
    """`rqa_role` -> highest known `cognito:groups` -> `user`."""
    claimed = claims.get("rqa_role")
    if isinstance(claimed, str) and claimed in ROLES:
        return claimed
    known = [g for g in groups_of(claims) if g in ROLES]
    return max(known, key=role_rank) if known else DEFAULT_ROLE


def groups_of(claims: Mapping[str, Any]) -> list[str]:
    raw = claims.get("cognito:groups")
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list):
        return []
    return [g for g in raw if isinstance(g, str)]


@dataclass(frozen=True)
class Principal:
    sub: str
    username: str
    groups: tuple[str, ...]
    role: str
    token: str = field(repr=False)

    def at_least(self, min_role: str) -> bool:
        return role_rank(self.role) >= role_rank(min_role)


class KeySource(Protocol):
    def key_for(self, kid: str) -> Any: ...


class JwksKeys:
    """Cognito JWKS over HTTPS, cached for `ttl_s`; an unknown `kid` refreshes once."""

    def __init__(
        self,
        url: str,
        *,
        ttl_s: float = 3600.0,
        client: httpx.Client | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.url = url
        self.ttl_s = ttl_s
        self._client = client
        self._clock = clock
        self._keys: dict[str, Any] = {}
        self._fetched_at: float | None = None

    def _fetch(self) -> None:
        client = self._client or httpx.Client(timeout=JWKS_TIMEOUT_S)
        try:
            response = client.get(self.url)
            response.raise_for_status()
            jwks = jwt.PyJWKSet.from_dict(response.json())
        except (httpx.HTTPError, ValueError, jwt.PyJWTError) as e:
            raise UnavailableError("JWKS not readable", hint="jwks") from e
        self._keys = {k.key_id: k.key for k in jwks.keys if k.key_id}
        self._fetched_at = self._clock()

    def key_for(self, kid: str) -> Any:
        stale = self._fetched_at is None or self._clock() - self._fetched_at > self.ttl_s
        if stale or kid not in self._keys:
            self._fetch()
        key = self._keys.get(kid)
        if key is None:
            raise KeyError(kid)
        return key


class FakeKeys:
    """Local mode: one RSA key made in memory at start; issues tokens shaped like Cognito's."""

    def __init__(self, issuer: str = FAKE_ISSUER, client_id: str = FAKE_CLIENT_ID) -> None:
        self.issuer = issuer
        self.client_id = client_id
        self._private = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def key_for(self, kid: str) -> Any:
        if kid != FAKE_KID:
            raise KeyError(kid)
        return self._private.public_key()

    def issue(
        self,
        sub: str,
        groups: Sequence[str] = (),
        *,
        ttl_s: int = FAKE_TOKEN_TTL_S,
        extra: Mapping[str, Any] | None = None,
        now: float | None = None,
    ) -> str:
        issued = int(now if now is not None else time.time())
        claims: dict[str, Any] = {
            "sub": sub,
            "username": sub,
            "iss": self.issuer,
            "client_id": self.client_id,
            "token_use": "access",
            "scope": "openid email",
            "iat": issued,
            "exp": issued + ttl_s,
            "jti": str(uuid.uuid4()),
        }
        if groups:
            claims["cognito:groups"] = list(groups)
        claims.update(extra or {})
        return jwt.encode(claims, self._private, algorithm="RS256", headers={"kid": FAKE_KID})


class TokenVerifier:
    """Verify one Cognito access token (signature, expiry, issuer, token_use, client_id)."""

    def __init__(self, *, issuer: str, client_id: str, keys: KeySource) -> None:
        self.issuer = issuer
        self.client_id = client_id
        self.keys = keys

    def verify(self, token: str) -> dict[str, Any]:
        try:
            header = jwt.get_unverified_header(token)
            kid = header.get("kid")
            if not isinstance(kid, str) or header.get("alg") not in ALGORITHMS:
                raise unauthorized()
            key = self.keys.key_for(kid)
            claims: dict[str, Any] = jwt.decode(
                token,
                key,
                algorithms=ALGORITHMS,
                issuer=self.issuer,
                options={
                    "require": ["exp", "iat", "iss", "sub", "token_use", "client_id"],
                    "verify_aud": False,
                },
            )
        except (jwt.PyJWTError, KeyError, ValueError, json.JSONDecodeError) as e:
            raise unauthorized() from e
        if claims.get("token_use") != "access" or claims.get("client_id") != self.client_id:
            raise unauthorized()
        if not isinstance(claims.get("sub"), str) or not claims["sub"]:
            raise unauthorized()
        return claims

    def principal(self, token: str) -> Principal:
        claims = self.verify(token)
        username = claims.get("username") or claims.get("cognito:username") or claims["sub"]
        return Principal(
            sub=str(claims["sub"]),
            username=str(username),
            groups=tuple(groups_of(claims)),
            role=role_of(claims),
            token=token,
        )


def verifier_of(request: Request) -> TokenVerifier:
    """The app's verifier (built by app.deps; ConfigError -> 500 when Cognito values are unset)."""
    deps = getattr(request.app.state, "deps", None)
    verifier = deps.verifier() if deps is not None else None
    if not isinstance(verifier, TokenVerifier):
        raise ConfigError("token verifier is not configured", hint="RQA_COGNITO_USER_POOL_ID")
    return verifier


def current_principal(request: Request) -> Principal:
    token = (request.headers.get(TOKEN_HEADER) or "").strip()
    if not token:
        raise unauthorized()
    return verifier_of(request).principal(token)


def require_role(min_role: str) -> Callable[[Request], Principal]:
    """Dependency: the caller with at least `min_role` (`user+`, `reviewer+`, ...)."""
    if min_role not in ROLES:
        raise ValueError("unknown role: " + min_role)

    def dependency(request: Request) -> Principal:
        principal = current_principal(request)
        if not principal.at_least(min_role):
            raise role_denied()
        return principal

    return dependency

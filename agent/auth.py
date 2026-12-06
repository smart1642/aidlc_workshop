"""The user of a request: the Cognito `sub` of the verified access token (09-retrieval-agent.md
1.1 · 6, GR-33). The only place that reads the user identity in the agent.

The Runtime's inbound JWT authorizer (Cognito discovery URL, allowed client = the SPA client)
has already checked the signature, expiry and client before the request reaches this code, so
the claims are read without verifying again. Never take `user_sub` from the request body.
Running this entry point without that authorizer (e.g. a local server reachable by others) would
trust any token: HANDOFF H-80 asks to confirm the authorizer after the first deploy.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Mapping
from typing import Any

from rqa_common.errors import ForbiddenError

BEARER = "bearer "


def _claims(token: str) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ForbiddenError("malformed token", hint="unauthorized")
    payload = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        data = json.loads(base64.urlsafe_b64decode(payload.encode("ascii")))
    except (ValueError, UnicodeDecodeError) as e:
        raise ForbiddenError("malformed token", hint="unauthorized") from e
    if not isinstance(data, dict):
        raise ForbiddenError("malformed token", hint="unauthorized")
    return data


def bearer_token(headers: Mapping[str, str] | None) -> str:
    """The Bearer token of the Authorization header (FORBIDDEN when there is none)."""
    value = ""
    for name, v in (headers or {}).items():
        if name.lower() == "authorization":
            value = v
    if not value.lower().startswith(BEARER):
        raise ForbiddenError("no bearer token", hint="unauthorized")
    return value[len(BEARER) :].strip()


def user_sub(headers: Mapping[str, str] | None) -> str:
    """`sub` of the Bearer token in the Authorization header (verified upstream by the Runtime)."""
    sub = _claims(bearer_token(headers)).get("sub")
    if not isinstance(sub, str) or not sub:
        raise ForbiddenError("token has no sub", hint="unauthorized")
    return sub

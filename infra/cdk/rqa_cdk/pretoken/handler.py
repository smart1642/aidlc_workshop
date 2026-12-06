"""Pre token generation trigger of `rqa-users` (Q13, 09-retrieval-agent.md 10, feature
`pretoken_lambda`, off by default; H-42).

Cedar P1 · P5 read a string claim `rqa_role`. When the policy engine can compare
`cognito:groups` directly this Lambda stays off; otherwise it puts the strongest group of the
user into `rqa_role` of the access token (and the ID token): admin > dev > reviewer > user, the
group precedence of RqaData. No group -> no claim (Cedar P1 then refuses every tool).

Event version V2_0 (access token customization). Nothing is read from the request body but the
groups Cognito already decided; the token's `sub` is never changed (GR-33).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

ROLE_CLAIM = "rqa_role"
ROLE_ORDER = ("admin", "dev", "reviewer", "user")  # = naming.COGNITO_GROUPS precedence


def role_of(groups: Any) -> str | None:
    """The strongest rqa group in `groups`, or None."""
    if not isinstance(groups, (list, tuple)):
        return None
    names = {g for g in groups if isinstance(g, str)}
    return next((r for r in ROLE_ORDER if r in names), None)


def handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    request = event.get("request")
    config = request.get("groupConfiguration") if isinstance(request, Mapping) else None
    groups = config.get("groupsToOverride") if isinstance(config, Mapping) else None
    role = role_of(groups)
    if role is None:
        return event
    claims = {"claimsToAddOrOverride": {ROLE_CLAIM: role}}
    response = event.setdefault("response", {})
    response["claimsAndScopeOverrideDetails"] = {
        "accessTokenGeneration": dict(claims),
        "idTokenGeneration": dict(claims),
    }
    return event

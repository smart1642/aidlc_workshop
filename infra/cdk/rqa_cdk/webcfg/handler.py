"""CognitoCallback custom resource handler (13-infra-security-ops.md 3.6, D-096 · D-100).

RqaData's SPA client `rqa-spa` lists only `http://localhost:5173/`; RqaWeb adds the CloudFront
site root here (the stacks would otherwise depend on each other in a cycle).

- Create / Update: DescribeUserPoolClient -> add `Url` to CallbackURLs and LogoutURLs (an Update
  whose old `Url` differs removes the old one) -> UpdateUserPoolClient with EVERY writable
  attribute sent again (an attribute left out falls back to its default).
- Delete: remove `Url` only; a client or pool that is gone already is fine.

Resource properties: UserPoolId · ClientId · Url · ConfigHash (RqaData's client settings hash,
only there so a changed client makes this run again). boto3 comes from the Lambda runtime.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from typing import Any

LOG = logging.getLogger("rqa.webcfg")
LOG.setLevel(os.environ.get("RQA_LOG_LEVEL", "INFO"))
PHYSICAL_ID = "rqa-cognito-callback"
REQUIRED = ("UserPoolId", "ClientId", "Url")
# Writable attributes of UpdateUserPoolClient that DescribeUserPoolClient returns.
WRITABLE = (
    "ClientName",
    "RefreshTokenValidity",
    "AccessTokenValidity",
    "IdTokenValidity",
    "TokenValidityUnits",
    "ReadAttributes",
    "WriteAttributes",
    "ExplicitAuthFlows",
    "SupportedIdentityProviders",
    "CallbackURLs",
    "LogoutURLs",
    "DefaultRedirectURI",
    "AllowedOAuthFlows",
    "AllowedOAuthScopes",
    "AllowedOAuthFlowsUserPoolClient",
    "AnalyticsConfiguration",
    "PreventUserExistenceErrors",
    "EnableTokenRevocation",
    "EnablePropagateAdditionalUserContextData",
    "AuthSessionValidity",
    "RefreshTokenRotation",
)
URL_LISTS = ("CallbackURLs", "LogoutURLs")
GONE = ("ResourceNotFoundException",)


def _client() -> Any:  # pragma: no cover - needs boto3 (in the Lambda runtime)
    import boto3

    return boto3.client("cognito-idp")


def _props(raw: Mapping[str, Any] | None) -> dict[str, str]:
    props = dict(raw or {})
    missing = [k for k in REQUIRED if not props.get(k)]
    if missing:
        raise ValueError("missing resource properties: " + ", ".join(missing))
    url = str(props["Url"])
    if not url.startswith("https://") or not url.endswith("/"):
        raise ValueError("Url must be https://…/")
    return {k: str(v) for k, v in props.items()}


def update_request(
    described: Mapping[str, Any], add: str | None, remove: tuple[str, ...]
) -> dict[str, Any]:
    """UpdateUserPoolClient arguments: every writable attribute, URLs changed."""
    request: dict[str, Any] = {
        "UserPoolId": described["UserPoolId"],
        "ClientId": described["ClientId"],
    }
    for key in WRITABLE:
        if key in described:
            request[key] = described[key]
    for key in URL_LISTS:
        urls = [u for u in described.get(key) or [] if u not in remove]
        if add and add not in urls:
            urls.append(add)
        request[key] = urls
    if request.get("DefaultRedirectURI") in remove:
        request.pop("DefaultRedirectURI")
    return request


def _error_code(e: Exception) -> str:
    response = getattr(e, "response", None)
    if isinstance(response, Mapping):
        return str(response.get("Error", {}).get("Code", ""))
    return ""


def apply(client: Any, props: Mapping[str, str], add: str | None, remove: tuple[str, ...]) -> None:
    described = client.describe_user_pool_client(
        UserPoolId=props["UserPoolId"], ClientId=props["ClientId"]
    )["UserPoolClient"]
    client.update_user_pool_client(**update_request(described, add, remove))


def on_event(event: Mapping[str, Any], context: Any = None, client: Any = None) -> dict[str, Any]:
    kind = event.get("RequestType")
    props = _props(event.get("ResourceProperties"))
    cognito = client or _client()
    url = props["Url"]
    if kind in ("Create", "Update"):
        old = (event.get("OldResourceProperties") or {}).get("Url")
        remove = (str(old),) if kind == "Update" and old and old != url else ()
        apply(cognito, props, url, remove)
        LOG.info("callback added")
    elif kind == "Delete":
        try:
            apply(cognito, props, None, (url,))
        except Exception as e:
            if _error_code(e) not in GONE:
                raise
            LOG.info("client already gone")
    else:
        raise ValueError("unknown RequestType: " + str(kind))
    return {"PhysicalResourceId": PHYSICAL_ID, "Data": {"Url": url}}

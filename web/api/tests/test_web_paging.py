"""WB-09 (11-web.md 5 · 10 · 14, D-169): list rules (`limit` 1..200, opaque `cursor`) and the
role decision fed by the Q13 Pre-token Lambda (`rqa_role` claim) or by `cognito:groups`."""

from __future__ import annotations

from typing import Any

import pytest

from rqa_cdk.pretoken.handler import handler as pretoken
from rqa_web.auth import role_of
from rqa_web.errors import WebError
from rqa_web.paging import LIMIT_MAX, Page, decode_cursor, encode_cursor


def test_page_walks_a_list_to_the_end() -> None:
    rows = list(range(7))
    first = Page.of(3, None).slice(rows)
    assert first["items"] == [0, 1, 2]
    second = Page.of(3, first["next_cursor"]).slice(rows)
    assert second["items"] == [3, 4, 5]
    last = Page.of(3, second["next_cursor"]).slice(rows)
    assert last == {"items": [6], "next_cursor": None}
    assert Page.of(None, None).limit == 50
    assert Page.of(LIMIT_MAX, None).slice([]) == {"items": [], "next_cursor": None}


@pytest.mark.parametrize("limit", [0, -1, LIMIT_MAX + 1, True])
def test_limit_out_of_range_is_invalid(limit: Any) -> None:
    with pytest.raises(WebError) as e:
        Page.of(limit, None)
    assert (e.value.status, e.value.detail) == (400, "limit")


@pytest.mark.parametrize(
    "cursor", ["%%%", "bm90IGpzb24", encode_cursor(0)[:-2] + "!!", "eyJvIjotMX0", "W10", "x" * 65]
)
def test_bad_cursor_is_invalid(cursor: str) -> None:
    with pytest.raises(WebError) as e:
        decode_cursor(cursor)
    assert e.value.detail == "cursor"


def test_cursor_round_trip() -> None:
    assert decode_cursor(encode_cursor(150)) == 150
    assert decode_cursor("") == decode_cursor(None) == 0


def _pretoken_claims(groups: list[str]) -> dict[str, Any]:
    event: dict[str, Any] = {"request": {"groupConfiguration": {"groupsToOverride": groups}}}
    out = pretoken(event)
    details = (out.get("response") or {}).get("claimsAndScopeOverrideDetails") or {}
    added = (details.get("accessTokenGeneration") or {}).get("claimsToAddOrOverride") or {}
    return {"cognito:groups": groups, **added}


@pytest.mark.parametrize(
    ("groups", "role"),
    [
        (["user"], "user"),
        (["reviewer", "user"], "reviewer"),
        (["dev"], "dev"),
        (["user", "admin", "dev"], "admin"),
        ([], "user"),
        (["guests"], "user"),
    ],
)
def test_pretoken_claim_and_groups_give_the_same_role(groups: list[str], role: str) -> None:
    """D-163 8: with or without the Pre-token Lambda, require_role() decides the same role."""
    assert role_of(_pretoken_claims(groups)) == role
    assert role_of({"cognito:groups": groups}) == role

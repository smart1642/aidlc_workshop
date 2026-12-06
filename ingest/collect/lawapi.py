"""National law Open API client (06-collect-dates.md 6.2, H-24 · H-29 · H-61).

Not called by any automatic test: tests pass a fake Transport. The base URL comes only from
sources.yaml `api.base_url` (people add it by PR, H-61); without it the API rows are
BLOCKED(api_not_configured). The key is the Secrets Manager value named by `api.secret`
(`rqa/law-api`, H-24) and is read here only; URLs are masked in logs (rqa_common.logging).

TODO(H-29): the request parameters and the response element names below are the received
design's reading of the API and are not confirmed on a real response yet. After the first
`tests/live` run, cut the response down to a short fixture and fix FIELDS / ITEM_TAGS.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, unquote, urlencode, urlsplit

from .core import R
from .http import Response, Transport

ITEM_TAGS = {"law": "law", "admrul": "admrul"}  # TODO(H-29)
# Our field name -> response element per API kind. TODO(H-29)
FIELDS: dict[str, dict[str, str]] = {
    "law": {
        "id": "법령ID",
        "name": "법령명한글",
        "effective": "시행일자",
        "promulgated": "공포일자",
        "promulgation_no": "공포번호",
        "revision_kind": "제개정구분명",
        "repealed": "폐지일자",
    },
    "admrul": {
        "id": "행정규칙ID",
        "name": "행정규칙명",
        "effective": "시행일자",
        "promulgated": "발령일자",
        "promulgation_no": "발령번호",
        "revision_kind": "제개정구분명",
        "repealed": "폐지일자",
    },
}
ID_PARAM = {"law": "lawId", "admrul": "admRulId"}  # api_params key that skips the name search
_PAIR_RE = re.compile(r"\((\d+),(\d{8})\)\s*$")


class ApiError(Exception):
    def __init__(self, status: str, reason: str, detail: str = "") -> None:
        super().__init__(reason + (": " + detail if detail else ""))
        self.status = status
        self.reason = reason


def read_secret(name: str, client: Any = None) -> str:
    """The API key from Secrets Manager (value only, never logged)."""
    if client is None:
        import boto3

        client = boto3.client("secretsmanager")
    value = client.get_secret_value(SecretId=name)["SecretString"]
    return str(value).strip()


def version_pair(url: str) -> tuple[str, str] | None:
    """`…/법령/약사법/(20592,20241220)` -> (promulgation number, promulgation date)."""
    m = _PAIR_RE.search(unquote(urlsplit(url).path))
    return (m.group(1), m.group(2)) if m else None


def _iso(yyyymmdd: str | None) -> str | None:
    if yyyymmdd and re.fullmatch(r"\d{8}", yyyymmdd):
        return yyyymmdd[:4] + "-" + yyyymmdd[4:6] + "-" + yyyymmdd[6:]
    return None


@dataclass
class LawApi:
    base_url: str
    key: str
    transport: Transport
    user_agent: str
    connect_timeout: float = 10
    read_timeout: float = 30

    def _get(self, path: str, params: Mapping[str, str]) -> bytes:
        query = urlencode({"OC": self.key, "type": "XML", **params}, quote_via=quote)
        url = self.base_url.rstrip("/") + "/" + path + "?" + query
        resp: Response = self.transport.request(
            url,
            headers={"User-Agent": self.user_agent},
            connect_timeout=self.connect_timeout,
            read_timeout=self.read_timeout,
        )
        if resp.status != 200:
            raise ApiError("ERROR", "http_" + str(resp.status))
        return resp.body

    def search(self, kind: str, title: str) -> list[dict[str, str]]:
        """Name search -> items with our field names (TODO(H-29) exact-match behaviour)."""
        from defusedxml import ElementTree

        root = ElementTree.fromstring(self._get("lawSearch.do", {"target": kind, "query": title}))
        names = FIELDS[kind]
        out = []
        for node in root.iter(ITEM_TAGS[kind]):
            out.append(
                {ours: (node.findtext(theirs) or "").strip() for ours, theirs in names.items()}
            )
        return out

    def body(self, kind: str, api_id: str) -> bytes:
        return self._get("lawService.do", {"target": kind, "ID": api_id})

    def resolve(
        self, kind: str, title: str, url: str, api_params: Mapping[str, Any] | None
    ) -> tuple[str, dict[str, Any]]:
        """(api_id, api_fields) for a document item (6.2). ApiError on no match / ambiguity."""
        params = dict(api_params or {})
        pair = version_pair(url)
        if params.get(ID_PARAM[kind]) and pair is None:
            return str(params[ID_PARAM[kind]]), {}
        hits = [h for h in self.search(kind, title) if h.get("name") == title]
        if pair is not None:
            hits = [h for h in hits if (h.get("promulgation_no"), h.get("promulgated")) == pair]
        if not hits:
            raise ApiError("NOT_FOUND", R.API_NO_MATCH, title)
        if len({h.get("id") for h in hits}) > 1:
            raise ApiError("ERROR", R.API_AMBIGUOUS, str(len(hits)) + " matches")
        # one law id with several versions and no version pair: the latest promulgation
        hit = max(hits, key=lambda h: h.get("promulgated") or "")
        return hit["id"], api_fields(hit)


def api_fields(hit: Mapping[str, str]) -> dict[str, Any]:
    """Date fields for the `api_field` basis (10.2), ISO dates, empty values dropped."""
    out: dict[str, Any] = {
        "effective_date": _iso(hit.get("effective")),
        "published_at": _iso(hit.get("promulgated")),
        "promulgation_no": hit.get("promulgation_no") or None,
        "revision_kind": hit.get("revision_kind") or None,
        "repealed_date": _iso(hit.get("repealed")),
    }
    return {k: v for k, v in out.items() if v}

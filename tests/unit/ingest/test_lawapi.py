"""National law Open API client on a fake transport (06 6.2). TODO(H-29): fixture names."""

from __future__ import annotations

from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

from ingest.collect import lawapi
from ingest.collect.http import Response
from ingest.collect.lawapi import ApiError, LawApi
from tests.unit.ingest.fakes import FakeTransport

BASE = "https://api.example.test/DRF"


def _law(name: str, law_id: str, no: str, day: str) -> str:
    return (
        "<law><법령ID>" + law_id + "</법령ID><법령명한글>" + name + "</법령명한글>"
        "<시행일자>20250101</시행일자><공포일자>" + day + "</공포일자>"
        "<공포번호>" + no + "</공포번호><제개정구분명>일부개정</제개정구분명></law>"
    )


class Search(FakeTransport):
    def __init__(self, xml: str, status: int = 200) -> None:
        super().__init__()
        self.xml, self.status = xml, status

    def request(self, url: str, **kw: Any) -> Response:
        self.calls.append((url, dict(kw["headers"])))
        body = self.xml if "lawSearch.do" in url else "<법령>본문</법령>"
        return Response(self.status, url, {}, body.encode("utf-8"))


def _api(t: FakeTransport) -> LawApi:
    return LawApi(BASE, "fake-key", t, "rqa-collector/0.1.0")


def test_resolve_by_title_and_version_pair() -> None:
    xml = (
        "<LawSearch>"
        + _law("약사법", "001", "20592", "20241220")
        + _law("약사법", "001", "19000", "20230101")
        + _law("약사법 시행령", "002", "1", "20240101")
        + "</LawSearch>"
    )
    t = Search(xml)
    api_id, fields = _api(t).resolve(
        "law", "약사법", "https://x.test/법령/약사법/(20592,20241220)", None
    )
    assert api_id == "001"
    assert fields == {
        "effective_date": "2025-01-01",
        "published_at": "2024-12-20",
        "promulgation_no": "20592",
        "revision_kind": "일부개정",
    }
    q = parse_qs(urlsplit(t.urls()[0]).query)
    assert q["target"] == ["law"]
    assert q["query"] == ["약사법"]
    assert q["OC"] == ["fake-key"]


def test_ambiguous_and_no_match() -> None:
    xml = (
        "<r>"
        + _law("약사법", "001", "1", "20240101")
        + _law("약사법", "009", "2", "20240102")
        + "</r>"
    )
    with pytest.raises(ApiError) as info:
        _api(Search(xml)).resolve("law", "약사법", "https://x.test/법령/약사법", None)
    assert (info.value.status, info.value.reason) == ("ERROR", "api_ambiguous")
    with pytest.raises(ApiError) as info:
        _api(Search(xml)).resolve("law", "없는법", "https://x.test/법령/없는법", None)
    assert (info.value.status, info.value.reason) == ("NOT_FOUND", "api_no_match")


def test_id_param_skips_the_search_and_body_uses_the_id() -> None:
    t = Search("<r/>")
    api = _api(t)
    assert api.resolve("admrul", "고시", "https://x.test/행정규칙/고시", {"admRulId": "77"}) == (
        "77",
        {},
    )
    assert t.calls == []
    assert api.body("admrul", "77") == "<법령>본문</법령>".encode()
    assert parse_qs(urlsplit(t.urls()[0]).query)["ID"] == ["77"]


def test_http_error_and_helpers() -> None:
    with pytest.raises(ApiError, match="http_500"):
        _api(Search("<r/>", status=500)).search("law", "약사법")
    assert lawapi.version_pair("https://x.test/a/(1,20240101)") == ("1", "20240101")
    assert lawapi.version_pair("https://x.test/a/b") is None
    assert lawapi.api_fields({"effective": "2025", "promulgated": ""}) == {}


def test_read_secret_uses_the_given_client() -> None:
    class Client:
        def get_secret_value(self, SecretId: str) -> dict[str, str]:
            assert SecretId == "rqa/law-api"
            return {"SecretString": " fake \n"}

    assert lawapi.read_secret("rqa/law-api", Client()) == "fake"

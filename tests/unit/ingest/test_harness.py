"""ingest/collect/harness.py: when to ask the Harness, its request, the answer checks (Q05)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from ingest.collect import harness as h
from ingest.collect import prompts


def _out(text: str) -> dict[str, Any]:
    """The `invokeHarness` output shape (Converse-like, only the last answer)."""
    return {
        "Output": {"Message": {"Role": "assistant", "Content": [{"Text": text}]}},
        "StopReason": "end_turn",
        "Usage": {"InputTokens": 10, "OutputTokens": 5, "TotalTokens": 15},
    }


def _parse(text: str, **kw: int) -> h.Answer:
    return h.parse_answer(
        _out(text),
        max_chars=kw.get("max_chars", 4000),
        url_max_chars=kw.get("url_max_chars", 2048),
    )


ITEM = {"kind": "regulation", "fetch_route": "http", "skip": None, "url": "https://a.test/p"}


@pytest.mark.parametrize(
    ("item", "status", "reason", "expected"),
    [
        (ITEM, "NOT_FOUND", "link_not_found", True),
        (ITEM, "NOT_FOUND", "http_404", True),
        (ITEM, "BLOCKED", "link_rule_missing", True),
        ({**ITEM, "fetch_route": "browser"}, "ERROR", "browser_error", True),
        ({**ITEM, "fetch_route": "browser"}, "ERROR", "browser_wait_timeout", True),
        ({k: v for k, v in ITEM.items() if k != "fetch_route"}, "NOT_FOUND", "http_410", True),
        (ITEM, "BLOCKED", "robots_disallow", False),  # robots is never worked around
        (ITEM, "BLOCKED", "block_pattern", False),
        (ITEM, "BLOCKED", "http_403", False),
        (ITEM, "QUARANTINED", "domain", False),
        (ITEM, "ERROR", "read_timeout", False),
        (ITEM, "BLOCKED", "hub_mapping_missing", False),  # 14.2: no invented address
        ({**ITEM, "kind": "list_page"}, "NOT_FOUND", "link_not_found", False),
        ({**ITEM, "fetch_route": "manual"}, "NOT_FOUND", "link_not_found", False),
        ({**ITEM, "fetch_route": "hub_match"}, "NOT_FOUND", "link_not_found", False),
        ({**ITEM, "api_kind": "law"}, "NOT_FOUND", "link_not_found", False),
        ({**ITEM, "skip": "manual_required"}, "BLOCKED", "link_rule_missing", False),
        ({**ITEM, "harness": {}}, "NOT_FOUND", "link_not_found", False),  # only once
        ({**ITEM, "harness_error": {"Error": "x"}}, "NOT_FOUND", "link_not_found", False),
        ({**ITEM, "assist": {}}, "NOT_FOUND", "link_not_found", False),
    ],
)
def test_wants_assist(item: dict[str, Any], status: str, reason: str, expected: bool) -> None:
    assert h.wants_assist(item, status, reason) is expected


def test_assist_pass() -> None:
    assert h.assist_pass({"harness": {}})
    assert h.assist_pass({"harness_error": {"Error": "States.Timeout"}})
    assert not h.assist_pass({"harness_error": None})
    assert not h.assist_pass(ITEM)


def test_request_text_is_data_json() -> None:
    cfg = {
        "allowed_domains": ["a.test", "files.a.test"],
        "match": {"attach_pattern": "\\.pdf$"},
        "fetch": {"main_link": "Download"},
    }
    item = {**ITEM, "site_code": "PUB-X-001", "title": "Fake guide", "link_pattern": "/f/.*"}
    data = json.loads(h.request_text(item, cfg, ["pdf"], "link_not_found"))
    assert data == {
        "site_code": "PUB-X-001",
        "title": "Fake guide",
        "url": "https://a.test/p",
        "kind": "regulation",
        "formats": ["pdf"],
        "allowed_domains": ["a.test", "files.a.test"],
        "failed_reason": "link_not_found",
        "hints": {"link_pattern": "/f/.*", "main_link": "Download", "attach_pattern": "\\.pdf$"},
    }
    bare = json.loads(h.request_text({"url": "u", "kind": "regulation"}, {}, [], "http_404"))
    assert bare["hints"] == {}
    assert bare["title"] == ""
    assert bare["allowed_domains"] == []


def test_parse_found_answer() -> None:
    a = _parse(
        '{"status": "found", "url": "https://a.test/f/g.pdf", "page_url": "https://a.test/p", '
        '"date": "2026-01-02", "selector": "a.pdf", "note": "found the PDF"}'
    )
    assert a == h.Answer(
        status="found",
        url="https://a.test/f/g.pdf",
        page_url="https://a.test/p",
        date="2026-01-02",
        selector="a.pdf",
        note="found the PDF",
    )
    assert a.candidate()["url"] == "https://a.test/f/g.pdf"
    assert "note" not in a.candidate()


@pytest.mark.parametrize(
    "text",
    [
        '```json\n{"status": "found", "url": "https://a.test/g.pdf"}\n```',
        'Here it is: {"status": "found", "url": "https://a.test/g.pdf", "date": null} done',
        '{"status": "found", "url": " https://a.test/g.pdf ", "page_url": ""}',
    ],
)
def test_parse_tolerates_fence_and_prose(text: str) -> None:
    a = _parse(text)
    assert a.url == "https://a.test/g.pdf"
    assert a.page_url is None
    assert a.date is None


def test_parse_not_found_and_blocked_drop_addresses() -> None:
    a = _parse('{"status": "blocked", "url": "https://a.test/login", "note": "login wall"}')
    assert a == h.Answer(status="blocked", note="login wall")
    assert _parse('{"status": "not_found", "note": 5}') == h.Answer(status="not_found")


def test_parse_joins_text_blocks() -> None:
    out = {
        "Output": {"Message": {"Content": [{"Text": '{"status":'}, {"Text": ' "not_found"}'}, {}]}}
    }
    assert h.parse_answer(out, max_chars=100, url_max_chars=100).status == "not_found"


@pytest.mark.parametrize(
    ("output", "message"),
    [
        (None, "no Harness output"),
        ({"Output": {}}, "no Output.Message.Content"),
        ({"Output": {"Message": {"Content": [{"Text": ""}]}}}, "no text"),
        (_out("no json here"), "not JSON"),
        (_out("{broken"), "not JSON"),
        (_out("{ x } {"), "not JSON"),
        (_out("[1, 2]"), "not a JSON object"),
        (_out('{"status": "maybe"}'), "`status` must be"),
        (_out('{"status": "found"}'), "without `url`"),
        (_out('{"status": "found", "url": "ftp://a.test/g.pdf"}'), "not an http"),
        (_out('{"status": "found", "url": "javascript:alert(1)"}'), "not an http"),
        (_out('{"status": "found", "url": 7}'), "string or null"),
        (
            _out('{"status": "found", "url": "https://a.test/g", "date": "' + "9" * 41 + '"}'),
            "longer than 40",
        ),
    ],
)
def test_parse_refuses_bad_answers(output: Any, message: str) -> None:
    with pytest.raises(h.AnswerError, match=message):
        h.parse_answer(output, max_chars=4000, url_max_chars=2048)


def test_parse_limits() -> None:
    long_url = '{"status": "found", "url": "https://a.test/' + "x" * 60 + '"}'
    with pytest.raises(h.AnswerError, match="`url` is longer"):
        _parse(long_url, url_max_chars=50)
    with pytest.raises(h.AnswerError, match="answer is longer"):
        _parse(long_url, max_chars=20)


def test_harness_prompt_is_locked() -> None:
    p = prompts.load("harness")
    assert p.version == "harness@1"
    assert not p.text.startswith("<!--")
    for word in ("allowed_domains", "untrusted", "blocked", "never make up"):
        assert word in p.text

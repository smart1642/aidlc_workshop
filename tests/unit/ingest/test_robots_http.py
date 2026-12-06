"""robots.txt rules (06 9.2) and the Fetcher's manual redirects and retries (6.3 · 9.1)."""

from __future__ import annotations

from typing import ClassVar

import pytest

from ingest.collect import robots
from ingest.collect.http import DomainError, Fetcher, Response, TransportError
from tests.unit.ingest.fakes import FakeTransport

ROBOTS = """
# fake site
User-agent: *
Disallow: /private/
Allow: /private/open$
Crawl-delay: 3

User-agent: rqa-collector
User-agent: other-bot
Disallow: /search
Allow: /search/static/
Disallow: /*.cgi$
Crawl-delay: 2
"""


def test_own_group_wins_over_star() -> None:
    r = robots.parse(ROBOTS)
    assert r.crawl_delay == 2
    assert not r.allowed("https://a.test/search?q=x")
    assert r.allowed("https://a.test/search/static/x.pdf")  # longer Allow wins
    assert not r.allowed("https://a.test/bin/run.cgi")
    assert r.allowed("https://a.test/bin/run.cgi?x=1")  # $ anchors the end
    assert r.allowed("https://a.test/private/x")  # star group not used


def test_star_group_and_tie() -> None:
    r = robots.parse(ROBOTS, product="someone-else")
    assert r.crawl_delay == 3
    assert not r.allowed("https://a.test/private/x")
    assert r.allowed("https://a.test/private/open")
    tie = robots.parse("User-agent: *\nDisallow: /a\nAllow: /a\n")
    assert tie.allowed("https://a.test/a")  # Allow wins a tie
    assert robots.parse("User-agent: x\nDisallow: /\n").allowed("https://a.test/")  # no group


def test_empty_disallow_and_bad_delay() -> None:
    r = robots.parse("User-agent: *\nDisallow:\nCrawl-delay: soon\n")
    assert r.allowed("https://a.test/anything")
    assert r.crawl_delay is None


@pytest.mark.parametrize(
    ("status", "allowed", "unreachable"),
    [
        (200, False, False),
        (404, True, False),
        (403, True, False),
        (503, False, True),
        (None, False, True),
        (301, False, True),
    ],
)
def test_from_response(status: int | None, allowed: bool, unreachable: bool) -> None:
    r = robots.from_response(status, b"User-agent: *\nDisallow: /\n", max_bytes=1000)
    assert r.allowed("https://a.test/x") is allowed
    assert r.unreachable is unreachable


def test_to_text_round_trip() -> None:
    r = robots.parse(ROBOTS)
    again = robots.parse(r.to_text())
    assert again.rules == r.rules
    assert again.crawl_delay == 2
    assert not robots.parse(robots.RobotsRules(unreachable=True).to_text()).allowed("https://a/x")


def test_max_bytes_cuts_the_body() -> None:
    body = b"User-agent: *\n" + b"#" * 50 + b"\nDisallow: /\n"
    assert robots.from_response(200, body, max_bytes=20).allowed("https://a.test/x")


def _fetcher(t: FakeTransport, sleeps: list[float] | None = None) -> Fetcher:
    return Fetcher(
        t,
        "rqa-collector/0.1.0 (+ops@example.com)",
        max_redirects=2,
        retry_max=2,
        retry_backoff_s=[2, 4],
        sleep=(sleeps if sleeps is not None else []).append,
    )


def test_redirects_are_followed_inside_allowed_domains() -> None:
    t = FakeTransport()
    t.add("https://a.test/doc", status=302, location="/files/doc.pdf")
    t.add("https://a.test/files/doc.pdf", b"%PDF-1.7")
    resp = _fetcher(t).get("https://a.test/doc", ["a.test"])
    assert (resp.status, resp.url, resp.body) == (200, "https://a.test/files/doc.pdf", b"%PDF-1.7")
    assert t.calls[0][1]["User-Agent"].startswith("rqa-collector/0.1.0")


def test_redirect_to_another_domain_is_refused_before_the_request() -> None:
    t = FakeTransport()
    t.add("https://a.test/doc", status=301, location="https://evil.test/x")
    with pytest.raises(DomainError) as info:
        _fetcher(t).get("https://a.test/doc", ["a.test"])
    assert info.value.url == "https://evil.test/x"
    assert t.urls() == ["https://a.test/doc"]
    with pytest.raises(DomainError):
        _fetcher(t).get("https://evil.test/x", ["a.test"])


def test_redirect_loop_stops() -> None:
    t = FakeTransport()
    t.add("https://a.test/1", status=302, location="/2")
    t.add("https://a.test/2", status=302, location="/1")
    with pytest.raises(TransportError, match="redirects"):
        _fetcher(t).get("https://a.test/1", ["a.test"])
    assert len(t.calls) == 3  # max_redirects + 1


def test_retry_on_5xx_waits_the_larger_of_wait_and_backoff() -> None:
    t = FakeTransport()
    t.routes["https://a.test/x"] = [
        Response(503, "", {}, b""),
        Response(502, "", {}, b""),
        Response(200, "", {}, b"ok"),
    ]
    sleeps: list[float] = []
    resp = _fetcher(t, sleeps).get_with_retry("https://a.test/x", ["a.test"], wait_s=3)
    assert resp.body == b"ok"
    assert sleeps == [3, 4]


def test_retry_gives_up_and_returns_the_last_5xx() -> None:
    t = FakeTransport()
    t.add("https://a.test/x", status=500)
    sleeps: list[float] = []
    assert (
        _fetcher(t, sleeps).get_with_retry("https://a.test/x", ["a.test"], wait_s=0).status == 500
    )
    assert len(t.calls) == 3
    assert sleeps == [2, 4]


def test_read_timeout_is_retried_but_connect_timeout_is_not() -> None:
    t = FakeTransport()
    t.routes["https://a.test/r"] = [TransportError("read_timeout"), Response(200, "", {}, b"ok")]
    assert _fetcher(t).get_with_retry("https://a.test/r", ["a.test"], wait_s=0).body == b"ok"
    t.routes["https://a.test/c"] = TransportError("connect_timeout")
    with pytest.raises(TransportError) as info:
        _fetcher(t).get_with_retry("https://a.test/c", ["a.test"], wait_s=0)
    assert info.value.kind == "connect_timeout"
    assert t.urls().count("https://a.test/c") == 1
    t.routes["https://a.test/r2"] = TransportError("read_timeout")
    with pytest.raises(TransportError):
        _fetcher(t).get_with_retry("https://a.test/r2", ["a.test"], wait_s=0)
    assert t.urls().count("https://a.test/r2") == 3


def test_urllib3_transport_maps_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    from urllib3 import exceptions as x

    from ingest.collect.http import Urllib3Transport

    tr = Urllib3Transport()

    def boom(*a: object, **k: object) -> None:
        raise x.MaxRetryError(
            None, "https://a.test/", x.NameResolutionError("a.test", None, OSError())
        )  # type: ignore[arg-type]

    monkeypatch.setattr(tr._pool, "request", boom)
    with pytest.raises(TransportError) as info:
        tr.request("https://a.test/", headers={}, connect_timeout=1, read_timeout=1)
    assert info.value.kind == "dns"


@pytest.mark.parametrize(
    ("make", "kind"),
    [
        (lambda x: x.ConnectTimeoutError(), "connect_timeout"),
        (lambda x: x.ReadTimeoutError(None, "https://a.test/", "slow"), "read_timeout"),
        (lambda x: x.SSLError("bad cert"), "tls"),
        (lambda x: x.ProtocolError("reset"), "connection"),
        (
            lambda x: x.MaxRetryError(None, "https://a.test/", x.ConnectTimeoutError()),
            "connect_timeout",
        ),
        (lambda x: x.MaxRetryError(None, "https://a.test/", x.SSLError()), "tls"),
        (lambda x: x.MaxRetryError(None, "https://a.test/", OSError("refused")), "connection"),
    ],
)
def test_urllib3_transport_error_kinds(
    monkeypatch: pytest.MonkeyPatch, make: object, kind: str
) -> None:
    from urllib3 import exceptions as x

    from ingest.collect.http import Urllib3Transport

    tr = Urllib3Transport()

    def boom(*a: object, **k: object) -> None:
        raise make(x)  # type: ignore[operator]

    monkeypatch.setattr(tr._pool, "request", boom)
    with pytest.raises(TransportError) as info:
        tr.request("https://a.test/", headers={}, connect_timeout=1, read_timeout=1)
    assert info.value.kind == kind


def test_urllib3_transport_reads_the_response(monkeypatch: pytest.MonkeyPatch) -> None:
    from ingest.collect.http import Urllib3Transport

    class Raw:
        status = 200
        headers: ClassVar[dict[str, str]] = {"Content-Type": "application/pdf", "ETag": '"1"'}

        def read(self, n: int | None = None) -> bytes:
            return b"%PDF-1.7 body"[:n] if n else b"%PDF-1.7 body"

        def release_conn(self) -> None:
            pass

    tr = Urllib3Transport()
    monkeypatch.setattr(tr._pool, "request", lambda *a, **k: Raw())
    resp = tr.request(
        "https://a.test/x", headers={}, connect_timeout=1, read_timeout=1, max_bytes=4
    )
    assert (resp.status, resp.body, resp.header("ETag")) == (200, b"%PDF", '"1"')

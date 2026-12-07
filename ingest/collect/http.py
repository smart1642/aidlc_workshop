"""HTTP for collect: one transport port, manual redirects with a domain check (06 6.3 · 9.1).

`Transport` is the only thing that touches the network. Production uses `Urllib3Transport`
(no automatic redirects, no automatic retries); tests pass a fake. `Fetcher.get` follows at most
collect.max_redirects redirects itself and refuses a hop outside allowed_domains
(`DomainError` -> QUARANTINED(domain)). Retries (5xx, read timeout) wait the larger of wait_s and
collect.retry_backoff_s[n] through an injected `sleep`.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol
from urllib.parse import urljoin

from .core import R, domain_allowed


@dataclass
class Response:
    status: int
    url: str  # the URL that answered (after redirects for Fetcher.get)
    headers: dict[str, str] = field(default_factory=dict)  # lower-case names
    body: bytes = b""

    def header(self, name: str) -> str | None:
        return self.headers.get(name.lower())


class TransportError(Exception):
    """kind: connect_timeout · read_timeout · dns · tls · connection."""

    def __init__(self, kind: str, detail: str = "") -> None:
        super().__init__(kind + (": " + detail if detail else ""))
        self.kind = kind


class DomainError(Exception):
    def __init__(self, url: str) -> None:
        super().__init__("redirect or link outside allowed_domains: " + url)
        self.url = url


class Transport(Protocol):
    def request(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        connect_timeout: float,
        read_timeout: float,
        max_bytes: int | None = None,
    ) -> Response: ...


class Urllib3Transport:
    """urllib3 with redirect=False and retries=False (Fetcher does both)."""

    def __init__(self) -> None:
        import urllib3

        self._pool = urllib3.PoolManager(retries=False)

    def request(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        connect_timeout: float,
        read_timeout: float,
        max_bytes: int | None = None,
    ) -> Response:
        import urllib3
        from urllib3 import exceptions as x

        try:
            resp = self._pool.request(
                "GET",
                url,
                headers=dict(headers),
                redirect=False,
                preload_content=False,
                timeout=urllib3.Timeout(connect=connect_timeout, read=read_timeout),
            )
            body = resp.read(max_bytes) if max_bytes else resp.read()
            resp.release_conn()
        except x.NameResolutionError as e:  # a NewConnectionError, itself a ConnectTimeoutError
            raise TransportError("dns", str(e)[:200]) from None
        except x.ConnectTimeoutError as e:
            raise TransportError("connect_timeout", str(e)[:200]) from None
        except x.ReadTimeoutError as e:
            raise TransportError("read_timeout", str(e)[:200]) from None
        except x.SSLError as e:
            raise TransportError("tls", str(e)[:200]) from None
        except x.MaxRetryError as e:  # retries=False wraps the cause
            reason = e.reason
            if isinstance(reason, x.NameResolutionError):
                raise TransportError("dns") from None
            if isinstance(reason, x.ConnectTimeoutError):
                raise TransportError("connect_timeout") from None
            if isinstance(reason, x.SSLError):
                raise TransportError("tls") from None
            raise TransportError("connection", str(reason)[:200]) from None
        except x.HTTPError as e:
            raise TransportError("connection", str(e)[:200]) from None
        return Response(resp.status, url, {k.lower(): v for k, v in resp.headers.items()}, body)


REDIRECTS = (301, 302, 303, 307, 308)
RETRY_KINDS = ("read_timeout",)
FAIL_REASON = {
    "connect_timeout": R.CONNECT_TIMEOUT,
    "read_timeout": R.READ_TIMEOUT,
    "dns": R.DNS,
    "tls": R.TLS,
    "connection": R.CONNECT_TIMEOUT,
}


@dataclass
class Fetcher:
    transport: Transport
    user_agent: str
    connect_timeout: float = 10
    read_timeout: float = 30
    max_redirects: int = 5
    retry_max: int = 2
    retry_backoff_s: Sequence[float] = (2, 4)
    sleep: Callable[[float], None] = time.sleep

    def get(
        self,
        url: str,
        allowed: Sequence[str],
        *,
        max_bytes: int | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> Response:
        """GET with manual redirects. Every hop must be in `allowed` (DomainError otherwise).

        `extra_headers` (Q04: If-None-Match / If-Modified-Since) go with every hop; a 304 comes
        back as the response, like any other status that is not a redirect."""
        headers = {"User-Agent": self.user_agent, "Accept": "*/*", **(extra_headers or {})}
        current = url
        for _ in range(self.max_redirects + 1):
            if not domain_allowed(current, allowed):
                raise DomainError(current)
            resp = self.transport.request(
                current,
                headers=headers,
                connect_timeout=self.connect_timeout,
                read_timeout=self.read_timeout,
                max_bytes=max_bytes,
            )
            location = resp.header("location")
            if resp.status in REDIRECTS and location:
                current = urljoin(current, location)
                continue
            resp.url = current
            return resp
        raise TransportError("connection", "more than " + str(self.max_redirects) + " redirects")

    def get_with_retry(
        self,
        url: str,
        allowed: Sequence[str],
        *,
        wait_s: float,
        extra_headers: Mapping[str, str] | None = None,
    ) -> Response:
        """`get` + retries on 5xx and read timeouts (6.3). Other errors are raised at once."""
        attempt = 0
        while True:
            try:
                resp = self.get(url, allowed, extra_headers=extra_headers)
                if resp.status < 500 or attempt >= self.retry_max:
                    return resp
            except TransportError as e:
                if e.kind not in RETRY_KINDS or attempt >= self.retry_max:
                    raise
            backoff = self.retry_backoff_s[min(attempt, len(self.retry_backoff_s) - 1)]
            self.sleep(max(wait_s, backoff))
            attempt += 1

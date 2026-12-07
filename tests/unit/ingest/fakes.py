"""Fake HTTP for collect tests: a URL -> Response table, no sockets (06 9.3)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from ingest.collect.http import Response, TransportError

Answer = Response | TransportError | Callable[[], Response]


@dataclass
class FakeTransport:
    """Answers from `routes`; an unknown URL is a 404. Every call is kept in `calls`."""

    routes: dict[str, Answer | list[Answer]] = field(default_factory=dict)
    calls: list[tuple[str, dict[str, str]]] = field(default_factory=list)

    def add(self, url: str, body: bytes = b"", status: int = 200, **headers: str) -> None:
        h = {k.replace("_", "-").lower(): v for k, v in headers.items()}
        self.routes[url] = Response(status, url, h, body)

    def request(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        connect_timeout: float,
        read_timeout: float,
        max_bytes: int | None = None,
    ) -> Response:
        self.calls.append((url, dict(headers)))
        answer = self.routes.get(url, Response(404, url, {}, b"not found"))
        if isinstance(answer, list):
            answer = answer.pop(0) if len(answer) > 1 else answer[0]
        if isinstance(answer, TransportError):
            raise answer
        resp = answer() if callable(answer) else answer
        if resp.status == 200 and _not_modified(resp, headers):  # Q04 conditional requests
            return Response(304, url, {"etag": resp.header("etag") or ""}, b"")
        body = resp.body[:max_bytes] if max_bytes else resp.body
        return Response(resp.status, url, dict(resp.headers), body)

    def urls(self) -> list[str]:
        return [u for u, _ in self.calls]


def _not_modified(resp: Response, headers: Mapping[str, str]) -> bool:
    """A server that honours If-None-Match / If-Modified-Since (exact match only)."""
    etag, since = headers.get("If-None-Match"), headers.get("If-Modified-Since")
    if etag is not None:
        return etag == resp.header("etag")
    return since is not None and since == resp.header("last-modified")

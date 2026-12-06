"""robots.txt rules (06-collect-dates.md 9.2, RFC 9309).

Group: `User-agent: rqa-collector`, else `*`. Path match: the longest matching rule wins, Allow
wins a tie; `*` matches any run of characters and a trailing `$` anchors the end. Response:
200 = these rules, 4xx = no restriction, 5xx / timeout / connection failure = everything is
disallowed (`robots_unreachable`). The body is read up to collect.robots_max_bytes.
`Crawl-delay` (not in RFC 9309) is kept as a spacing hint (5.2).
"""

from __future__ import annotations

import contextlib
import re
from dataclasses import dataclass, field
from urllib.parse import unquote, urlsplit

from . import PRODUCT


@dataclass
class RobotsRules:
    rules: list[tuple[bool, str]] = field(default_factory=list)  # (allow, path pattern)
    crawl_delay: float | None = None
    unreachable: bool = False

    def allowed(self, url: str) -> bool:
        if self.unreachable:
            return False
        parts = urlsplit(url)
        path = unquote(parts.path or "/") + ("?" + parts.query if parts.query else "")
        best: tuple[int, bool] | None = None
        for allow, pattern in self.rules:
            if not pattern:
                continue
            if _match(pattern, path):
                key = (len(pattern), allow)
                if best is None or key > best:
                    best = key
        return True if best is None else best[1]

    def to_text(self) -> str:
        """Normalized copy for staging/crawl/run_id=…/robots/{host}.txt."""
        if self.unreachable:
            return "# unreachable\nUser-agent: *\nDisallow: /\n"
        lines = ["User-agent: " + PRODUCT]
        lines += [("Allow: " if a else "Disallow: ") + p for a, p in self.rules]
        if self.crawl_delay is not None:
            lines.append("Crawl-delay: " + str(self.crawl_delay))
        return "\n".join(lines) + "\n"


def _match(pattern: str, path: str) -> bool:
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    rx = "".join(".*" if c == "*" else re.escape(c) for c in unquote(body))
    return re.match(rx + ("$" if anchored else ""), path) is not None


def parse(text: str, product: str = PRODUCT) -> RobotsRules:
    """Rules of the group for `product`, else of `*`."""
    groups: list[tuple[list[str], list[tuple[bool, str]], float | None]] = []
    agents: list[str] = []
    rules: list[tuple[bool, str]] = []
    delay: float | None = None
    in_rules = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, value = (p.strip() for p in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if in_rules:
                groups.append((agents, rules, delay))
                agents, rules, delay, in_rules = [], [], None, False
            agents.append(value.lower())
        elif key in ("allow", "disallow"):
            in_rules = True
            rules.append((key == "allow", value))
        elif key == "crawl-delay":
            in_rules = True
            with contextlib.suppress(ValueError):
                delay = float(value)
    if agents:
        groups.append((agents, rules, delay))
    token = product.lower()
    for wanted in (token, "*"):
        chosen = [g for g in groups if wanted in g[0]]
        if chosen:
            merged_rules = [r for g in chosen for r in g[1]]
            delays = [g[2] for g in chosen if g[2] is not None]
            return RobotsRules(merged_rules, max(delays) if delays else None)
    return RobotsRules()


def from_response(status: int | None, body: bytes, *, max_bytes: int) -> RobotsRules:
    """status None = timeout / connection failure."""
    if status is None or status >= 500:
        return RobotsRules(unreachable=True)
    if 400 <= status < 500:
        return RobotsRules()
    if 200 <= status < 300:
        return parse(body[:max_bytes].decode("utf-8", errors="replace"))
    return RobotsRules(unreachable=True)  # an unfollowed redirect: treat as unreachable

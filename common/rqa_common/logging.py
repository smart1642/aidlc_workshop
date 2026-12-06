"""JSON log lines and EMF metrics (03-architecture.md 6.2, received 02 4.6).

One request or document = one JSON line. Context fields that travel with a request (`query_id`,
`trace_id`, `request_id`, `run_id`, D-026) are set once with `log_context()` and added to every line
written inside it, including lines written by code that never saw the request.

Never log secrets, tokens, the `Authorization` header, the law API `OC` value or DB passwords:
field names that look secret are replaced with "***" and URLs go through `mask_url`.
"""

from __future__ import annotations

import contextvars
import json
import os
import re
import sys
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import IO, Any, Optional
from urllib.parse import parse_qsl, urlsplit, urlunsplit

APP = "rqa"
NAMESPACE = "RQA"
LEVELS = ("INFO", "WARN", "ERROR")
MASK = "***"

# Query keys whose values are secrets (case-insensitive). `OC` is the law Open API key.
_SECRET_QUERY_KEYS = frozenset(
    {
        "oc",
        "key",
        "apikey",
        "api_key",
        "servicekey",
        "token",
        "access_token",
        "id_token",
        "signature",
        "x-amz-signature",
        "x-amz-credential",
        "x-amz-security-token",
        "password",
        "secret",
    }
)
# Field names that must never reach a log line with their value.
# Matched as a whole `_`-separated part: `tokens_in` (a count) is kept, `access_token` is masked.
_SECRET_FIELD_RE = re.compile(
    r"(^|[_-])(authorization|password|passwd|secret|token|api_?key|credentials?|cookie)($|[_-])",
    re.IGNORECASE,
)

_context: contextvars.ContextVar[Optional[dict[str, Any]]] = contextvars.ContextVar(
    "rqa_log_context", default=None
)


def current_context() -> dict[str, Any]:
    """A copy of the fields bound with `log_context()` in this task / thread."""
    return dict(_context.get() or {})


@contextmanager
def log_context(**fields: Any) -> Iterator[dict[str, Any]]:
    """Bind fields (query_id, trace_id, request_id, run_id ...) to every line written inside."""
    merged = dict(_context.get() or {})
    merged.update({k: v for k, v in fields.items() if v is not None})
    token = _context.set(merged)
    try:
        yield dict(merged)
    finally:
        _context.reset(token)


def mask_url(url: str) -> str:
    """Replace the values of secret query keys (OC=..., key=..., token=...) with ***."""
    parts = urlsplit(url)
    if not parts.query:
        return url
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    masked = "&".join(k + "=" + (MASK if k.lower() in _SECRET_QUERY_KEYS else v) for k, v in pairs)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, masked, parts.fragment))


def _clean(fields: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in fields.items():
        if _SECRET_FIELD_RE.search(key):
            out[key] = MASK
        else:
            out[key] = value
    return out


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class RqaLogger:
    """Logger for one component (`collect.download`, `parse`, `agent`, `web.api`, ...)."""

    def __init__(
        self,
        component: str,
        fields: Optional[Mapping[str, Any]] = None,
        *,
        stream: Optional[IO[str]] = None,
    ) -> None:
        self.component = component
        self._fields: dict[str, Any] = dict(fields or {})
        self._stream = stream

    def bind(self, **ctx: Any) -> RqaLogger:
        """A new logger with fixed fields (run_id, request_id, user_sub ...)."""
        fields = dict(self._fields)
        fields.update(ctx)
        return RqaLogger(self.component, fields, stream=self._stream)

    def _base(self, event: str, level: str) -> dict[str, Any]:
        line: dict[str, Any] = {
            "ts": _utc_now(),
            "level": level,
            "app": APP,
            "component": self.component,
            "env": os.environ.get("RQA_ENV", "dev"),
            "event": event,
        }
        git_sha = os.environ.get("RQA_GIT_SHA")
        if git_sha:
            line["git_sha"] = git_sha
        line.update(_context.get() or {})
        line.update(self._fields)
        return line

    def _write(self, line: Mapping[str, Any]) -> None:
        stream = self._stream if self._stream is not None else sys.stdout
        stream.write(json.dumps(_clean(line), ensure_ascii=False, default=str) + "\n")
        stream.flush()

    def event(self, event: str, **fields: Any) -> None:
        """Write one JSON line. `level` may be passed as a field (INFO, WARN, ERROR)."""
        level = str(fields.pop("level", "INFO")).upper()
        if level not in LEVELS:
            raise ValueError("level must be one of " + ", ".join(LEVELS))
        line = self._base(event, level)
        line.update(fields)
        self._write(line)

    def metrics(
        self,
        metrics: Mapping[str, float],
        *,
        dimensions: Mapping[str, str],
        unit: str = "Count",
    ) -> None:
        """Write one CloudWatch EMF line (namespace RQA)."""
        if not metrics:
            raise ValueError("metrics must not be empty")
        line = self._base("metrics", "INFO")
        line["_aws"] = {
            "Timestamp": int(time.time() * 1000),
            "CloudWatchMetrics": [
                {
                    "Namespace": NAMESPACE,
                    "Dimensions": [sorted(dimensions)],
                    "Metrics": [{"Name": name, "Unit": unit} for name in metrics],
                }
            ],
        }
        line.update(dimensions)
        line.update({name: float(value) for name, value in metrics.items()})
        self._write(line)


def get_logger(component: str) -> RqaLogger:
    return RqaLogger(component)

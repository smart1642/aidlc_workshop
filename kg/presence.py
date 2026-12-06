"""Reading `kg/presence.json` with a TTL cache (08-graph.md 11.2, D-079, GR-12).

The tool Lambda / Runtime reads the S3 object (key `PRESENCE_KEY`, one `s3:GetObject`) and keeps
it for `kg.presence_ttl_s` (start value 300 s). When the read fails or the object breaks its
schema, the bundle copy built in at build time is used (None when there is none); a later call
tries S3 again after the TTL. Python 3.9 syntax.
"""

from __future__ import annotations

import json
import time
from collections.abc import Mapping
from typing import Any, Callable, Optional

from kg import tbox
from rqa_common.errors import ConfigError, RqaError
from rqa_common.logging import get_logger

log = get_logger("kg.presence")
Reader = Callable[[], bytes]


def parse(data: bytes) -> dict[str, Any]:
    """Bytes -> a presence dict that passed kg/schema/presence.schema.json."""
    try:
        value = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise ConfigError("kg/presence.json is not JSON: " + str(e)) from e
    if not isinstance(value, Mapping):
        raise ConfigError("kg/presence.json is not an object")
    return tbox.check_presence(value)


class PresenceCache:
    """`get()` = the presence dict of at most `ttl_s` ago (S3 first, then the bundle copy)."""

    def __init__(
        self,
        read: Reader,
        ttl_s: float,
        fallback: Optional[Reader] = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._read = read
        self._fallback = fallback
        self._ttl = float(ttl_s)
        self._clock = clock
        self._value: Optional[dict[str, Any]] = None
        self._at: Optional[float] = None
        self.source: str = "none"

    def _load(self, reader: Reader, source: str) -> Optional[dict[str, Any]]:
        try:
            value = parse(reader())
        except (RqaError, OSError) as e:
            log.event("presence_read_failed", level="WARN", source=source, error=str(e)[:300])
            return None
        self.source = source
        return value

    def get(self) -> Optional[dict[str, Any]]:
        now = self._clock()
        if self._at is not None and now - self._at < self._ttl:
            return self._value
        value = self._load(self._read, "s3")
        if value is None and self._fallback is not None:
            value = self._load(self._fallback, "bundle")
        if value is None:
            self.source = "none"
        self._value, self._at = value, now
        return value

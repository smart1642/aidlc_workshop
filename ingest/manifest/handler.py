"""`rqa-manifest-lambda` (07-parse-ingest-kb.md 8.2 state 1 `ValidateManifest`).

Event (the ingest state machine input + its execution name):

    {"manifest_key": "manifests/collect-2026-12-07-2.json", "ingest_run_id": "ingest-2026-12-07-2"}

Reads the manifest, checks it against the contract (manifest.schema.json via its model), keeps
`kind = regulation` items with `action = ingest` (a `version_of` row already comes as its
parent's regulation, 06 6.4), groups them by doc_id (`fetched_at` ascending when present, else
manifest order) and returns

    {manifest_key, manifest_run_id, ingest_run_id, target_account, groups: [{doc_id, items}],
     n, now_epoch, lock_expires_epoch}

Any `action = invalidate` item fails the run with `invalidate_not_supported` (D-042, Q09).
The state machine does no date arithmetic: the lock times come from here (D-102).
Reads S3 only.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from rqa_common import ports
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError, InvalidError
from rqa_common.schemas import Manifest, parse

MANIFEST_KEY_RE = re.compile(r"^manifests/[a-z]+-\d{4}-\d{2}-\d{2}(-\d+)?\.json$")
RUN_ID_RE = re.compile(r"^collect-(\d{4}-\d{2}-\d{2}(?:-\d+)?)$")


class InvalidateNotSupported(InvalidError):
    """`action = invalidate` items are the Q09 path; the 1st phase stops the run."""


@dataclass
class Deps:
    store: ports.ObjectStore
    lock_ttl_s: int
    now: Callable[[], float] = field(default=time.time)


def from_env() -> Deps:
    rt = ports.runtime()
    if rt.object_store is None:
        raise ConfigError("the runtime profile needs an object_store adapter")
    return Deps(store=rt.object_store, lock_ttl_s=thresholds().get_int("ingest.lock_ttl_s"))


def ingest_run_id(manifest_run_id: str) -> str:
    """`collect-2026-12-07-2` -> `ingest-2026-12-07-2` (07 8.1, D-102)."""
    m = RUN_ID_RE.match(manifest_run_id)
    if not m:
        raise InvalidError("manifest run_id must be collect-YYYY-MM-DD[-n]: " + manifest_run_id)
    return "ingest-" + m.group(1)


def group_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """[{doc_id, items}] in first-seen order; inside a group `fetched_at` ascending (stable)."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        groups.setdefault(str(item["doc_id"]), []).append(item)
    return [
        {"doc_id": doc_id, "items": sorted(members, key=lambda i: str(i.get("fetched_at") or ""))}
        for doc_id, members in groups.items()
    ]


def run(event: Mapping[str, Any], deps: Deps) -> dict[str, Any]:
    key = str(event.get("manifest_key") or "")
    if not MANIFEST_KEY_RE.match(key):
        raise InvalidError("manifest_key must be manifests/{run_id}.json: " + repr(key))
    data = json.loads(deps.store.get(key).decode("utf-8"))
    manifest = parse(Manifest, data)
    expected = ingest_run_id(manifest.run_id)
    given = event.get("ingest_run_id")
    if given and given != expected:
        raise InvalidError("ingest_run_id " + str(given) + " does not match " + expected)
    raw: list[dict[str, Any]] = list(data["items"])
    if any(i.get("action") == "invalidate" for i in raw):
        raise InvalidateNotSupported("invalidate_not_supported")
    items = [
        i
        for i in raw
        if i.get("action") == "ingest" and i.get("kind", "regulation") == "regulation"
    ]
    now = int(deps.now())
    return {
        "manifest_key": key,
        "manifest_run_id": manifest.run_id,
        "ingest_run_id": expected,
        "target_account": manifest.target_account or "",
        "groups": group_items(items),
        "n": len(items),
        "now_epoch": now,
        "lock_expires_epoch": now + deps.lock_ttl_s,
    }


def handler(event: Mapping[str, Any], context: Any = None) -> dict[str, Any]:
    return run(event, from_env())

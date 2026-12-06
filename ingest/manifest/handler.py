"""`rqa-manifest-lambda` (07-parse-ingest-kb.md 8.2 state 1 `ValidateManifest`).

Event (the ingest state machine input + its execution name):

    {"manifest_key": "manifests/collect-2026-12-07-2.json", "ingest_run_id": "ingest-2026-12-07-2"}

Reads the manifest, checks it against the contract (manifest.schema.json via its model), keeps
`kind = regulation` items with `action = ingest` (a `version_of` row already comes as its
parent's regulation, 06 6.4), groups them by doc_id (`fetched_at` ascending when present, else
manifest order) and returns

    {manifest_key, manifest_run_id, ingest_run_id, target_account, trigger, allow_shrink,
     groups: [{doc_id, source, items, invalidated}], invalidations: [{pk, sk, doc_id, version_id, reason}],
     n, now_epoch, lock_expires_epoch}

Q09 (07 17.2, D-042): an `action = invalidate` item names a version (`version_id` + `reason`);
it is resolved here to its registry VER item (Query `VER#{version_id}#`, the one with the item's
`file_sha` when the day has several) and the state machine marks it (`MarkInvalid`). Its
document gets a group (with no items when nothing else of it came) so Map B compares the new
neighbour pair. An unknown version fails the run (`invalidate_target_not_found`).
`allow_shrink` (state machine input, read from `execution_input` = `$$.Execution.Input`, D-076)
is passed through to the Glue jobs as one argument value: the reason, or `none` (Glue gets no
empty argument).
The state machine does no date arithmetic: the lock times come from here (D-102).
Reads S3 and (for invalidations) the registry.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Optional

from rqa_common import ports
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError, InvalidError
from rqa_common.schemas import Manifest, parse

NO_SHRINK = "none"  # glue/load.py reads it as no release
MANIFEST_KEY_RE = re.compile(r"^manifests/[a-z]+-\d{4}-\d{2}-\d{2}(-\d+)?\.json$")
RUN_ID_RE = re.compile(r"^collect-(\d{4}-\d{2}-\d{2}(?:-\d+)?)$")


ALLOW_SHRINK_MAX = 500


class InvalidateTargetNotFound(InvalidError):
    """An `action = invalidate` item names a version the registry does not have."""


@dataclass
class Deps:
    store: ports.ObjectStore
    lock_ttl_s: int
    now: Callable[[], float] = field(default=time.time)
    registry: Optional[ports.Registry] = None


def from_env() -> Deps:
    rt = ports.runtime()
    if rt.object_store is None or rt.registry is None:
        raise ConfigError("the runtime profile needs object_store and registry adapters")
    return Deps(
        store=rt.object_store,
        lock_ttl_s=thresholds().get_int("ingest.lock_ttl_s"),
        registry=rt.registry,
    )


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
        {
            "doc_id": doc_id,
            "source": str(members[0]["source"]),
            "items": sorted(members, key=lambda i: str(i.get("fetched_at") or "")),
        }
        for doc_id, members in groups.items()
    ]


def resolve_invalidation(registry: ports.Registry, item: Mapping[str, Any]) -> dict[str, Any]:
    """The registry VER item an `action = invalidate` item names -> {pk, sk, doc_id, ...}."""
    version_id = str(item.get("version_id") or "")
    reason = str(item.get("reason") or "").strip()
    if not version_id or not reason:
        raise InvalidError("invalidate item needs version_id and reason: " + str(item["doc_id"]))
    pk = "DOC#" + str(item["source"]) + "#" + str(item["doc_id"])
    found = registry.query(pk, "VER#" + version_id + "#")
    if len(found) > 1 and item.get("file_sha"):
        found = [v for v in found if v.get("file_sha") == item["file_sha"]]
    if len(found) != 1:
        raise InvalidateTargetNotFound(
            "invalidate_target_not_found: "
            + pk
            + " "
            + version_id
            + " ("
            + str(len(found))
            + " matches)"
        )
    return {
        "pk": pk,
        "sk": str(found[0]["SK"]),
        "doc_id": str(item["doc_id"]),
        "version_id": version_id,
        "reason": reason[:500],
    }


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
    asked = [i for i in raw if i.get("action") == "invalidate"]
    registry = deps.registry
    if asked and registry is None:
        raise ConfigError("invalidate items need the registry adapter")
    invalidations = [resolve_invalidation(registry, i) for i in asked] if registry else []
    items = [
        i
        for i in raw
        if i.get("action") == "ingest" and i.get("kind", "regulation") == "regulation"
    ]
    groups = group_items(items)
    gone: dict[str, list[str]] = {}
    for inv in invalidations:
        gone.setdefault(inv["doc_id"], []).append(inv["version_id"])
    for group in groups:
        group["invalidated"] = sorted(gone.pop(group["doc_id"], []))
    source_of = {inv["doc_id"]: inv["pk"].split("#")[1] for inv in invalidations}
    groups += [
        {"doc_id": d, "source": source_of[d], "items": [], "invalidated": sorted(v)}
        for d, v in gone.items()
    ]
    given = event.get("execution_input")
    raw = (given if isinstance(given, Mapping) else {}).get("allow_shrink")
    allow = str(event.get("allow_shrink") or raw or "").strip()
    if len(allow) > ALLOW_SHRINK_MAX:
        raise InvalidError("allow_shrink is one short reason (at most 500 characters)")
    now = int(deps.now())
    return {
        "manifest_key": key,
        "manifest_run_id": manifest.run_id,
        "ingest_run_id": expected,
        "target_account": manifest.target_account or "",
        "trigger": manifest.trigger,
        "allow_shrink": allow or NO_SHRINK,
        "groups": groups,
        "invalidations": invalidations,
        "n": len(items),
        "now_epoch": now,
        "lock_expires_epoch": now + deps.lock_ttl_s,
    }


def handler(event: Mapping[str, Any], context: Any = None) -> dict[str, Any]:
    return run(event, from_env())

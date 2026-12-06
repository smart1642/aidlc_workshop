"""Re-normalize past bodies when `hash_norm_version` changed (06-collect-dates.md 7.1 · 14.1, Q04).

`HASH_NORM_VERSION` goes up when the normalization rules or the extraction library locks change.
Without this step every document of the next run would hash differently and come out `CHANGED`.
Before a versioned row is judged NEW / CHANGED, the stored `raw/` bodies of the versions written
under another `hash_norm_version` are hashed again with today's rules; if one matches, the row is
`UNCHANGED` and points to that version. Nothing about the version changes (its `SK` keeps the old
hash); the new hash is cached on the version as `renorm_hash` + `renorm_version` (appended
attributes) so the next run does not read the body again.

Rows without versions (`list_page` · `not_a_regulation`) keep no body in `raw/`: they are not
re-normalized (their next run may be CHANGED once; they are never loaded).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from rqa_common.config import Thresholds
from rqa_common.enums import CollectStatus

from . import core
from .core import HASH_NORM_VERSION, VERSIONED_KINDS, Judgement, Prior
from .store import Store


@dataclass(frozen=True)
class HashRules:
    """The content-hash settings of the document (sources.yaml `hash` + thresholds)."""

    mode: str
    strip_patterns: Sequence[str]
    min_chars: int
    formats: Sequence[str]
    unzip_max_bytes: int
    scan_min_chars: int
    html_sniff_bytes: int


def rehash(data: bytes, rules: HashRules) -> str | None:
    """The content hash of stored bytes under today's rules; None if they no longer open."""
    check = core.check_file(
        data,
        formats=list(rules.formats),
        content_type=None,
        size={},
        unzip_max_bytes=rules.unzip_max_bytes,
        scan_min_chars=rules.scan_min_chars,
        html_sniff_bytes=rules.html_sniff_bytes,
    )
    if not check.ok:
        return None
    chash, _ = core.content_hash(
        data,
        check.text,
        mode=rules.mode,
        strip_patterns=rules.strip_patterns,
        min_chars=rules.min_chars,
        scanned=check.needs_ocr,
    )
    return chash


def stale_versions(prior: Prior) -> list[Mapping[str, Any]]:
    """Versions written under another hash_norm_version, the one LATEST points to first."""
    latest_sk = str((prior.latest or {}).get("ver_sk") or "")
    stale = [
        v
        for v in prior.versions
        if v.get("hash_norm_version") not in (None, "", HASH_NORM_VERSION) and v.get("s3_key")
    ]
    stale.sort(key=lambda v: (str(v.get("SK")) != latest_sk, -int(v.get("version_ord") or 0)))
    return stale


def rejudge(
    store: Store,
    thresholds: Thresholds,
    kind: str,
    file_sha: str,
    chash: str,
    prior: Prior,
    judgement: Judgement,
    rules: HashRules,
) -> Judgement:
    """`judgement` again with the stale versions re-hashed; the first judgement if none match."""
    if kind not in VERSIONED_KINDS or judgement.status == CollectStatus.UNCHANGED.value:
        return judgement
    stale = stale_versions(prior)
    if not stale:
        return judgement
    budget = thresholds.get_int("collect.renorm_max_versions")
    fresh: dict[str, str] = {}  # SK -> hash under today's rules
    for v in stale:
        sk = str(v["SK"])
        if v.get("renorm_version") == HASH_NORM_VERSION and v.get("renorm_hash"):
            fresh[sk] = str(v["renorm_hash"])
            continue
        if budget <= 0:
            continue
        budget -= 1
        new = rehash(store.objects.get(str(v["s3_key"])), rules)
        if new is None:
            continue
        fresh[sk] = new
        store.registry.transact(
            [
                {
                    "Update": {
                        "Key": {"PK": v["PK"], "SK": sk},
                        "UpdateExpression": "SET renorm_hash = :h, renorm_version = :v",
                        "ConditionExpression": "attribute_exists(SK)",
                        "ExpressionAttributeValues": {":h": new, ":v": HASH_NORM_VERSION},
                    }
                }
            ]
        )
    if not fresh:
        return judgement
    versions = [
        {**v, "content_hash": fresh.get(str(v.get("SK")), v.get("content_hash"))}
        for v in prior.versions
    ]
    latest = dict(prior.latest) if prior.latest else None
    if latest and str(latest.get("ver_sk")) in fresh:
        latest["content_hash"] = fresh[str(latest["ver_sk"])]
    again = core.judge(
        kind, file_sha, chash, Prior(latest=latest, doc=prior.doc, versions=versions)
    )
    if again.status != CollectStatus.UNCHANGED.value:
        return judgement
    return Judgement(again.status, judgement.prev_content_hash, again.same_version)

"""parser_version (07-parse-ingest-kb.md 7.1, D-039).

`parse-{semver}+kordoc-{v}+rules-{h8}`:
- `semver` = ingest.parse.VERSION. The Python packages of the uv `parse` group (pdfplumber,
  kordoc SDK, ...) and rqa_common.dates belong to it: `lock_fingerprint()` hashes their locked
  versions with DATES_VERSION and tests/unit/parse/test_version.py fails when the fingerprint
  changed under the same semver.
- `kordoc` = the exact engine version in ingest/parse/package.json (outside the Python lock).
- `h8` = sha256(clause_rules.yaml LF bytes + "\\n" + key-sorted JSON of the document's
  `{parse, date_rules, expected_clauses}`)[:8]. Readers compare the whole string only.
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from collections.abc import Mapping
from typing import Any

from rqa_common.dates import DATES_VERSION
from rqa_common.errors import InvalidError

from . import VERSION
from .adapters.kordoc import engine_version
from .rules import Rules

LOCK_GROUP = "parse"
ROOT_PACKAGE = "rqa"


def doc_config(doc_row: Mapping[str, Any] | None) -> dict[str, Any]:
    """The part of a document row that changes how it is parsed (h8 input)."""
    row = doc_row or {}
    return {
        "parse": row.get("parse"),
        "date_rules": row.get("date_rules"),
        "expected_clauses": row.get("expected_clauses"),
    }


def rules_hash(rules_bytes: bytes, doc_row: Mapping[str, Any] | None) -> str:
    payload = json.dumps(doc_config(doc_row), sort_keys=True, ensure_ascii=False, default=str)
    digest = hashlib.sha256(rules_bytes + b"\n" + payload.encode("utf-8"))
    return digest.hexdigest()[:8]


def parser_version(
    rules: Rules,
    doc_row: Mapping[str, Any] | None,
    *,
    kordoc: str | None = None,
    semver: str = VERSION,
) -> str:
    v = kordoc or engine_version()
    return "parse-" + semver + "+kordoc-" + v + "+rules-" + rules_hash(rules.raw, doc_row)


def _norm(name: str) -> str:
    return name.lower().replace("_", "-").replace(".", "-")


def locked_group(lock_text: str, group: str = LOCK_GROUP) -> list[str]:
    """`name==version` of every package the group pulls in (transitively), sorted."""
    lock = tomllib.loads(lock_text)
    packages: dict[str, list[dict[str, Any]]] = {}
    for p in lock.get("package", []):
        packages.setdefault(_norm(p["name"]), []).append(p)
    root = next((p for p in packages.get(ROOT_PACKAGE, [])), None)
    if root is None or group not in (root.get("dev-dependencies") or {}):
        raise InvalidError("uv.lock has no dependency group " + repr(group))
    todo: list[tuple[str, tuple[str, ...]]] = [
        (_norm(d["name"]), tuple(d.get("extra", ()))) for d in root["dev-dependencies"][group]
    ]
    seen: set[tuple[str, str]] = set()
    done: set[tuple[str, tuple[str, ...]]] = set()
    while todo:
        name, extras = todo.pop()
        if (name, extras) in done:
            continue
        done.add((name, extras))
        for p in packages.get(name, []):
            seen.add((name, str(p.get("version", ""))))
            deps = list(p.get("dependencies", []))
            for extra in extras:
                deps.extend((p.get("optional-dependencies") or {}).get(extra, []))
            todo.extend((_norm(d["name"]), tuple(d.get("extra", ()))) for d in deps)
    return sorted(n + "==" + v for n, v in seen)


def lock_fingerprint(lock_text: str, dates_version: str = DATES_VERSION) -> str:
    lines = [*locked_group(lock_text), "rqa_common.dates=" + dates_version]
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()[:16]

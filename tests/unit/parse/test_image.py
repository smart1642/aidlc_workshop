"""Static checks of the parse container (03-architecture.md 2.3 · 3.3, AGENTS.md 2.1).

The image itself is built and smoke-tested by a person (H-31); these tests keep its inputs pinned:
base images with tag + digest, Node = .nvmrc, kordoc = package.json = package-lock.json, and the
engine's npm licences outside GPL / AGPL (a dual "MIT OR GPL" licence is used as MIT).
"""

from __future__ import annotations

import json
import re

from tests.unit.helpers import REPO_ROOT

PARSE = REPO_ROOT / "ingest/parse"
DOCKERFILE = (PARSE / "Dockerfile").read_text(encoding="utf-8")
LOCK = json.loads((PARSE / "package-lock.json").read_text(encoding="utf-8"))
_GPL_RE = re.compile(r"(?<![A-Za-z])A?GPL")


def licence_ok(expr: str | None) -> bool:
    """SPDX expression usable without GPL / AGPL terms (`A OR B` needs one usable side)."""
    if not expr:
        return False
    text = expr.strip().strip("()")
    if " OR " in text:
        return any(licence_ok(part) for part in text.split(" OR "))
    return not _GPL_RE.search(text)


def test_licence_ok() -> None:
    assert licence_ok("MIT")
    assert licence_ok("(MIT OR GPL-3.0-or-later)")
    assert licence_ok("(MIT AND Zlib)")
    assert not licence_ok("GPL-3.0")
    assert not licence_ok("AGPL-3.0-only")
    assert not licence_ok("(GPL-2.0 AND MIT)")
    assert not licence_ok(None)


def test_base_images_are_pinned_by_digest() -> None:
    froms = re.findall(r"^FROM\s+(?:--platform=\S+\s+)?(\S+)", DOCKERFILE, re.MULTILINE)
    assert len(froms) == 3
    for image in froms:
        assert re.search(r":[0-9][^@]*@sha256:[0-9a-f]{64}$", image), image
    nvmrc = (REPO_ROOT / ".nvmrc").read_text(encoding="utf-8").strip()
    assert any(img.startswith("node:" + nvmrc + "-") for img in froms)
    assert "ingest.parse.handler.handler" in DOCKERFILE
    assert "--omit=optional --ignore-scripts" in DOCKERFILE


def test_engine_lock_matches_package_json_and_licences() -> None:
    pkg = json.loads((PARSE / "package.json").read_text(encoding="utf-8"))
    pinned = pkg["dependencies"]["kordoc"]
    assert LOCK["packages"]["node_modules/kordoc"]["version"] == pinned
    assert LOCK["packages"][""]["dependencies"] == pkg["dependencies"]
    bad = {
        name: meta.get("license")
        for name, meta in LOCK["packages"].items()
        if name and not meta.get("optional") and not licence_ok(meta.get("license"))
    }
    assert not bad, bad

"""Static checks of the Runtime container (09 8.1, AGENTS.md 2.1). A person builds and runs it
(HANDOFF H-81); these tests keep its inputs pinned and its build context complete."""

from __future__ import annotations

import re

from tests.unit.helpers import REPO_ROOT

DOCKERFILE = (REPO_ROOT / "agent" / "Dockerfile").read_text(encoding="utf-8")
PARSE_DOCKERFILE = (REPO_ROOT / "ingest" / "parse" / "Dockerfile").read_text(encoding="utf-8")
IGNORE = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
_FROM_RE = re.compile(r"^FROM\s+(?:--platform=\S+\s+)?(\S+)", re.MULTILINE)


def test_base_images_pinned_and_shared_with_parse() -> None:
    froms = _FROM_RE.findall(DOCKERFILE)
    assert len(froms) == 2
    for image in froms:
        assert re.search(r":[0-9][^@]*@sha256:[0-9a-f]{64}$", image), image
    assert set(froms) <= set(_FROM_RE.findall(PARSE_DOCKERFILE))
    assert "--platform=linux/arm64" in DOCKERFILE


def test_entry_point_group_and_bundle_root() -> None:
    assert '"-m", "agent.app"' in DOCKERFILE
    assert "--group agent" in DOCKERFILE
    assert "--require-hashes" in DOCKERFILE
    assert "RQA_BUNDLE_ROOT=/opt/rqa" in DOCKERFILE
    assert "EXPOSE 8080" in DOCKERFILE
    assert re.search(r"^USER \d+", DOCKERFILE, re.MULTILINE)


def test_every_copied_folder_is_in_the_build_context() -> None:
    copied = re.findall(r"^COPY (?!--from)(\S+)", DOCKERFILE, re.MULTILINE)
    allowed = {line[1:] for line in IGNORE if line.startswith("!")}
    for path in copied:
        assert path in allowed, path
    assert {"agent/", "tools/", "glue/"} <= allowed

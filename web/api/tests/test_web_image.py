"""Static checks of the web API container (11-web.md 4.1 · 7, AGENTS.md 2.1). A person builds and
runs it (HANDOFF H-86); these tests keep its inputs pinned and its build context complete."""

from __future__ import annotations

import re

from web_helpers import REPO_ROOT

DOCKERFILE = (REPO_ROOT / "web" / "api" / "Dockerfile").read_text(encoding="utf-8")
IGNORE = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
_FROM_RE = re.compile(r"^FROM\s+(?:--platform=\S+\s+)?(\S+)", re.MULTILINE)


def test_base_images_pinned_by_tag_and_digest() -> None:
    froms = _FROM_RE.findall(DOCKERFILE)
    assert len(froms) == 3
    for image in froms:
        assert re.search(r":[0-9][^@]*@sha256:[0-9a-f]{64}$", image), image
    assert any("aws-lambda-adapter" in image for image in froms)
    assert "--platform=linux/arm64" in DOCKERFILE


def test_lwa_streaming_port_and_entry_point() -> None:
    assert "AWS_LWA_INVOKE_MODE=response_stream" in DOCKERFILE
    assert "AWS_LWA_PORT=8080" in DOCKERFILE
    assert "/opt/extensions/lambda-adapter" in DOCKERFILE
    assert '"rqa_web.main:app"' in DOCKERFILE
    assert "--package rqa-web-api" in DOCKERFILE
    assert "--require-hashes" in DOCKERFILE
    assert "RQA_AUTH_MODE" not in DOCKERFILE
    assert re.search(r"^USER \d+", DOCKERFILE, re.MULTILINE)


def test_every_copied_path_is_in_the_build_context() -> None:
    copied = re.findall(r"^COPY (?!--from)(\S+)", DOCKERFILE, re.MULTILINE)
    allowed = {line[1:] for line in IGNORE if line.startswith("!")}
    for path in copied:
        assert path in allowed, path
    assert {"web/api/rqa_web/", "tools/", "kg/", "config/", "contracts/"} <= allowed

"""Static checks of the browser container (06-collect-dates.md 14.3, AGENTS.md 2.1).

The image itself is built by a person and checked on one browser row per agency (H-42); these
tests keep its inputs pinned: base images with tag + digest, the Playwright image version equal
to the `browser` group's playwright pin (pyproject.toml and uv.lock), Korean fonts, the handler
path, and every copied folder let through by the root .dockerignore.
"""

from __future__ import annotations

import re
import tomllib

from tests.unit.helpers import REPO_ROOT

DOCKERFILE = (REPO_ROOT / "ingest/collect/browser/Dockerfile").read_text(encoding="utf-8")
FROMS = re.findall(r"^FROM\s+(?:--platform=\S+\s+)?(\S+)", DOCKERFILE, re.MULTILINE)


def _group_pin(name: str) -> str:
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    (pin,) = [p for p in data["dependency-groups"]["browser"] if p.startswith(name + "==")]
    return pin.split("==", 1)[1]


def _locked(name: str) -> str:
    lock = tomllib.loads((REPO_ROOT / "uv.lock").read_text(encoding="utf-8"))
    (pkg,) = [p for p in lock["package"] if p["name"] == name]
    return str(pkg["version"])


def test_base_images_are_pinned_by_digest() -> None:
    assert len(FROMS) == 2
    for image in FROMS:
        assert re.search(r":v?[0-9][^@]*@sha256:[0-9a-f]{64}$", image), image
    assert "--platform=linux/arm64 mcr.microsoft.com/playwright/python:" in DOCKERFILE


def test_playwright_image_matches_the_python_pin() -> None:
    (image,) = [i for i in FROMS if i.startswith("mcr.microsoft.com/playwright/python:")]
    tag = image.split(":", 1)[1].split("@", 1)[0]
    m = re.fullmatch(r"v(\d+\.\d+\.\d+)-noble-arm64", tag)
    assert m, tag
    assert m.group(1) == _group_pin("playwright") == _locked("playwright")
    assert _group_pin("awslambdaric") == _locked("awslambdaric")


def test_fonts_entry_point_and_bundle_root() -> None:
    assert "fonts-noto-cjk" in DOCKERFILE  # Hangul (received 06 §14: headless crash)
    assert '"-m", "awslambdaric"' in DOCKERFILE
    (cmd,) = re.findall(r'^CMD \["([\w.]+)"\]', DOCKERFILE, re.MULTILINE)
    module, func = cmd.rsplit(".", 1)
    assert (REPO_ROOT / (module.replace(".", "/") + ".py")).is_file()
    assert func == "handler"
    assert "RQA_BUNDLE_ROOT=/var/task" in DOCKERFILE
    assert "--group browser" in DOCKERFILE
    assert "--require-hashes" in DOCKERFILE


def test_copied_paths_pass_the_dockerignore() -> None:
    allowed = [
        line[1:].rstrip("/")
        for line in (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if line.startswith("!")
    ]
    sources = [
        part
        for line in re.findall(r"^COPY (?!--from)(.+)$", DOCKERFILE, re.MULTILINE)
        for part in line.split()[:-1]
    ]
    assert sources
    for src in sources:
        path = src.rstrip("/")
        assert any(path == a or path.startswith(a + "/") for a in allowed), src
        assert (REPO_ROOT / path).exists(), src

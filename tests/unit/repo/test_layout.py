"""Folder skeleton equals the tree in agent-docs/design/03-architecture.md 3.1 (P00 U4)."""

from __future__ import annotations

import re
import subprocess

from tests.unit.helpers import REPO_ROOT

# Generated output, never committed (03-architecture.md 3.1: build/ is a `make` product).
NOT_COMMITTED = {"build"}


def _tree_block() -> list[str]:
    text = (REPO_ROOT / "agent-docs/design/03-architecture.md").read_text(encoding="utf-8")
    section = text.split("### 3.1 ", 1)[1].split("### 3.2 ", 1)[0]
    return section.split("```text", 1)[1].split("```", 1)[0].splitlines()


def tree_folders() -> set[str]:
    """Every folder named in the tree, as a path relative to the repo root."""
    folders: set[str] = set()
    stack: list[str] = []
    for line in _tree_block()[1:]:  # first line is the repo root
        m = re.match(r"^((?:│  |   )*)[├└]─ (.+?)(?:\s{2,}#.*)?$", line)
        if not m:
            continue
        depth = len(m.group(1)) // 3
        names = [n.strip() for n in m.group(2).split(" · ")]
        dirs = [n.rstrip("/") for n in names if n.endswith("/")]
        stack = stack[:depth]
        for d in dirs:
            folders.add("/".join([*stack, d]))
        if len(dirs) == 1:
            stack.append(dirs[0])
        else:
            stack.append("")  # a line of several items has no children
    return {f for f in folders if "" not in f.split("/")}


def tracked_folders() -> set[str]:
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],  # noqa: S607
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    folders: set[str] = set()
    for path in out.splitlines():
        parts = path.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            folders.add("/".join(parts[:i]))
    return folders


def test_tree_parser_reads_nested_and_joined_entries() -> None:
    folders = tree_folders()
    assert {"common/rqa_common", "tools/search", "ingest/sfn", "web/spa", "tests/live"} <= folders
    assert {"infra/cdk", "db/migrations", ".githooks", "archive", "scripts"} <= folders
    assert len(folders) >= 30


def test_every_tree_folder_exists_in_git() -> None:
    missing = sorted(tree_folders() - NOT_COMMITTED - tracked_folders())
    assert not missing, "folders in 03-architecture.md 3.1 but not in git: " + ", ".join(missing)


def test_build_folder_is_ignored() -> None:
    result = subprocess.run(
        ["git", "check-ignore", "-q", "build/lambda/x.zip"],  # noqa: S607
        cwd=REPO_ROOT,
        check=False,
    )
    assert result.returncode == 0

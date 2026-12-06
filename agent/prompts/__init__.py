"""Prompts are Git files with a version lock (09-retrieval-agent.md 4, D-060).

`versions.lock` holds `{file: {version, sha256}}`. `load(node)` refuses a file whose sha256 does
not match the lock: changing a prompt without a new `{node}@{n}` fails the tests (and the
Runtime start). The first line of each file is an HTML comment and is not sent to the model.
"""

from __future__ import annotations

import functools
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from rqa_common.errors import ConfigError

PROMPT_DIR = Path(__file__).resolve().parent
LOCK_FILE = PROMPT_DIR / "versions.lock"
NODES = ("query", "router", "evaluate", "compose")


@dataclass(frozen=True)
class Prompt:
    node: str
    version: str
    text: str


def file_sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _lock() -> dict[str, dict[str, str]]:
    try:
        data = json.loads(LOCK_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ConfigError("cannot read agent/prompts/versions.lock") from e
    if not isinstance(data, dict):
        raise ConfigError("versions.lock must map files to {version, sha256}")
    return data


@functools.lru_cache(maxsize=8)
def load(node: str) -> Prompt:
    if node not in NODES:
        raise ConfigError("unknown prompt node: " + repr(node))
    name = node + ".md"
    entry = _lock().get(name)
    if not entry:
        raise ConfigError("versions.lock has no entry for " + name)
    path = PROMPT_DIR / name
    if file_sha256(path) != entry.get("sha256"):
        raise ConfigError(
            name + " changed without a new version", hint="raise the version in versions.lock"
        )
    version = str(entry.get("version") or "")
    if not version.startswith(node + "@") or not version[len(node) + 1 :].isdigit():
        raise ConfigError(name + ": version must be " + node + "@<integer>")
    lines = path.read_text(encoding="utf-8").splitlines()
    body = "\n".join(lines[1:] if lines and lines[0].startswith("<!--") else lines).strip()
    return Prompt(node=node, version=version, text=body)


def versions() -> dict[str, str]:
    return {n: load(n).version for n in NODES}

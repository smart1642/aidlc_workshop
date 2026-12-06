"""Collect prompts: Git files with a version lock (06-collect-dates.md 14.5, D-060 pattern).

`versions.lock` holds `{file: {version, sha256}}`. `load(name)` refuses a file whose sha256 does
not match the lock, so changing a prompt without a new `{name}@{n}` fails the tests and the Lambda
start. The first line of each file is an HTML comment and is not sent to the model.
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
NAMES = ("reason", "reason_verify", "harness")  # harness: Q05 (14.4)


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    text: str


def file_sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _lock(lock_file: Path) -> dict[str, dict[str, str]]:
    try:
        data = json.loads(lock_file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ConfigError("cannot read ingest/collect/prompts/versions.lock") from e
    if not isinstance(data, dict):
        raise ConfigError("versions.lock must map files to {version, sha256}")
    return data


def load_from(directory: Path, name: str) -> Prompt:
    """One prompt of `directory` checked against its versions.lock."""
    if name not in NAMES:
        raise ConfigError("unknown collect prompt: " + repr(name))
    file_name = name + ".md"
    entry = _lock(directory / "versions.lock").get(file_name)
    if not entry:
        raise ConfigError("versions.lock has no entry for " + file_name)
    path = directory / file_name
    if file_sha256(path) != entry.get("sha256"):
        raise ConfigError(
            file_name + " changed without a new version", hint="raise the version in versions.lock"
        )
    version = str(entry.get("version") or "")
    if not version.startswith(name + "@") or not version[len(name) + 1 :].isdigit():
        raise ConfigError(file_name + ": version must be " + name + "@<integer>")
    lines = path.read_text(encoding="utf-8").splitlines()
    body = "\n".join(lines[1:] if lines and lines[0].startswith("<!--") else lines).strip()
    return Prompt(name=name, version=version, text=body)


@functools.lru_cache(maxsize=4)
def load(name: str) -> Prompt:
    return load_from(PROMPT_DIR, name)

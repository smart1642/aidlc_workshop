"""Dependency licence gate (agent-docs/design/03-architecture.md 2.4, P00).

Reads the metadata of every distribution installed in the current environment (run it with
`uv run`, after `uv sync --locked --all-groups`) and fails when one is forbidden by name
(PyMuPDF, ...) or carries a GPL / AGPL licence. LGPL is allowed. No network.

Usage: uv run python scripts/check_deps.py
Known false positives go in ALLOW with a reason.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Iterable
from importlib import metadata

# 03-architecture.md 2.4 "쓰지 않는 것": packages, normalized names.
FORBIDDEN = {
    "pymupdf": "PyMuPDF is AGPL (03-architecture.md 2.4)",
    "fitz": "PyMuPDF import name (03-architecture.md 2.4)",
    "pymupdfb": "PyMuPDF binary wheel (03-architecture.md 2.4)",
}
# name -> reason, for a package whose metadata looks GPL but is not (none yet).
ALLOW: dict[str, str] = {}

_SPDX_RE = re.compile(r"(?<![A-Za-z])A?GPL-\d")
_TEXT_RE = re.compile(
    r"(?<![A-Za-z])(A?GPL(v\d)?|GNU (Affero )?General Public License)(?![A-Za-z])"
)


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def licence_problem(fields: dict[str, str | None], classifiers: Iterable[str]) -> str | None:
    """Why this metadata is GPL / AGPL, or None. LGPL ("Lesser") is fine."""
    for c in classifiers:
        if c.startswith("License ::") and "General Public License" in c and "Lesser" not in c:
            return c
    expr = fields.get("License-Expression") or ""
    if _SPDX_RE.search(expr.replace("LGPL", "")):
        return "License-Expression: " + expr
    text = (fields.get("License") or "").strip()
    first = text.splitlines()[0] if text else ""
    lesser = "Lesser" in first or "LGPL" in first
    if len(first) <= 80 and not lesser and _TEXT_RE.search(first):
        return "License: " + first
    return None


def problems(dists: Iterable[metadata.Distribution]) -> list[str]:
    out: list[str] = []
    for dist in dists:
        name = normalize(dist.metadata["Name"] or "")
        if name in ALLOW:
            continue
        if name in FORBIDDEN:
            out.append(name + ": forbidden package (" + FORBIDDEN[name] + ")")
            continue
        meta = dist.metadata
        fields = {k: meta.get(k) for k in ("License", "License-Expression")}
        why = licence_problem(fields, meta.get_all("Classifier") or [])
        if why:
            out.append(name + ": GPL/AGPL licence (" + why + ")")
    return sorted(set(out))


def main() -> int:
    dists = list(metadata.distributions())
    found = problems(dists)
    for line in found:
        print("FAIL [deps] " + line)
    if found:
        print("check_deps: FAILED (03-architecture.md 2.4)")
        return 1
    print("check_deps: OK (" + str(len(dists)) + " distributions)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

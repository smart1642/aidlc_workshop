"""Backward-compatibility check of the contracts (05-contracts.md 1.3, D-027 · D-103).

A MINOR bump copies the previous schema and example to contracts/examples/history/ as
`{name}@{version}.schema.json` and `{name}@{version}.json` (never edited afterwards). A schema in a
sub-folder keeps that folder under history/ (`history/tool_outputs/get_clause@1.0.json` for
`tool_outputs/get_clause.schema.json`). This check:

- every history example passes the current schema;
- history schema vs current schema: no `required` change, no property dropped, no type change,
  no enum value dropped (nested objects, `items` and local `$ref` included);
- the current `x-schema-version` is `1.x` and not below the largest history version.

Usage: uv run python scripts/contract_compat.py [contracts_dir]   (exit 1 on a finding)
Only jsonschema and the standard library. `make contracts` runs it through tests/unit/contracts.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

HISTORY = Path("examples/history")
_HISTORY_RE = re.compile(r"^(?P<name>.+)@(?P<version>1\.\d+)(?P<schema>\.schema)?\.json$")
_VERSION_RE = re.compile(r"^1\.(\d+)$")


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _minor(version: str) -> int:
    m = _VERSION_RE.match(version)
    if not m:
        raise ValueError("not a 1.x version: " + repr(version))
    return int(m.group(1))


def _resolve(node: Any, root: Any) -> Any:
    while isinstance(node, dict) and isinstance(node.get("$ref"), str):
        ref = node["$ref"]
        if not ref.startswith("#/"):
            return node
        target = root
        for part in ref[2:].split("/"):
            target = target[part]
        node = target
    return node


def _types(node: dict[str, Any]) -> set[str] | None:
    t = node.get("type")
    if t is None:
        return None
    return {t} if isinstance(t, str) else set(t)


def compare(
    old: Any, new: Any, *, where: str = "$", old_root: Any = None, new_root: Any = None
) -> list[str]:
    """Findings that make `new` a breaking (MAJOR) change of `old`."""
    old_root = old if old_root is None else old_root
    new_root = new if new_root is None else new_root
    old, new = _resolve(old, old_root), _resolve(new, new_root)
    if not isinstance(old, dict) or not isinstance(new, dict):
        return []
    out: list[str] = []
    old_t, new_t = _types(old), _types(new)
    if old_t is not None and (new_t is None or not old_t <= new_t):
        out.append(
            where + ": type changed " + str(sorted(old_t)) + " -> " + str(sorted(new_t or []))
        )
    if "enum" in old and "enum" in new:  # dropping the whole enum only loosens the field
        dropped = [v for v in old["enum"] if v not in new["enum"]]
        if dropped:
            out.append(where + ": enum values dropped " + json.dumps(dropped, ensure_ascii=False))
    if sorted(old.get("required", [])) != sorted(new.get("required", [])):
        out.append(
            where
            + ": required changed "
            + str(sorted(old.get("required", [])))
            + " -> "
            + str(sorted(new.get("required", [])))
        )
    old_p, new_p = old.get("properties", {}), new.get("properties", {})
    for name in old_p:
        if name not in new_p:
            out.append(where + "." + name + ": property dropped")
        else:
            out.extend(
                compare(
                    old_p[name],
                    new_p[name],
                    where=where + "." + name,
                    old_root=old_root,
                    new_root=new_root,
                )
            )
    if isinstance(old.get("items"), dict) and isinstance(new.get("items"), dict):
        out.extend(
            compare(
                old["items"], new["items"], where=where + "[]", old_root=old_root, new_root=new_root
            )
        )
    return out


def _validator(schema: Any) -> Any:
    import jsonschema

    return jsonschema.Draft202012Validator(schema)


def check(contracts: Path) -> list[str]:
    """Every finding over contracts/examples/history (empty list = compatible)."""
    history = contracts / HISTORY
    findings: list[str] = []
    latest: dict[str, int] = {}
    for path in sorted(history.rglob("*.json")) if history.is_dir() else []:
        label = path.relative_to(history).as_posix()
        m = _HISTORY_RE.match(path.name)
        if not m:
            findings.append(label + ": not {name}@{1.x}[.schema].json")
            continue
        folder = path.parent.relative_to(history)
        name, version = (folder / m.group("name")).as_posix(), m.group("version")
        current_path = contracts / (name + ".schema.json")
        if not current_path.is_file():
            findings.append(label + ": no current schema " + current_path.name)
            continue
        current = _load(current_path)
        latest[name] = max(latest.get(name, -1), _minor(version))
        if m.group("schema"):
            findings.extend(label + " " + f for f in compare(_load(path), current))
        else:
            errors = [e.message for e in _validator(current).iter_errors(_load(path))]
            findings.extend(label + ": old example fails the current schema: " + e for e in errors)
    for name, minor in sorted(latest.items()):
        current = _load(contracts / (name + ".schema.json"))
        version = current.get("x-schema-version", "1.0")
        try:
            ok = _minor(version) >= minor
        except ValueError as e:
            findings.append(name + ": " + str(e))
            continue
        if not ok:
            findings.append(
                name + ": x-schema-version " + version + " is below history 1." + str(minor)
            )
    return findings


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    contracts = Path(args[0]) if args else Path("contracts")
    findings = check(contracts)
    for f in findings:
        print("contract_compat: " + f)
    print("contract_compat: " + ("FAILED" if findings else "OK"))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())

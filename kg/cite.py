"""Citation rules of kg/cite_patterns.yaml: compile, find, fill the target (08-graph.md 7.4, KG-10).

Pure functions shared by `kg.lint` and the REFERENCES builder (glue/references.py).
- `target` template: `{name}` = the named group's value, `{name?prefix}` = prefix + value only
  when the group matched (else empty), reserved `{self_source}` / `{self_doc_id}` (same_doc only)
  and `{law_source}` / `{law_doc_id}` (a pattern with a `law` group, resolved through the
  reg_vocab regulation rows by the caller; unresolved -> no target -> ExternalRef, D-152).
- Overlaps: the larger `priority`, then the longer match, then the earlier start; one match per
  span. Python 3.9 syntax.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Optional

from rqa_common.errors import ConfigError

SELF_VARS = ("self_source", "self_doc_id")
LAW_VARS = ("law_source", "law_doc_id")
LAW_GROUP = "law"
VAR_RE = re.compile(r"\{([a-z_]+)(\?([^}]*))?\}")


@dataclass(frozen=True)
class Pattern:
    id: str
    source: str
    regex: re.Pattern[str]
    scope: str
    target: str
    confidence: float
    priority: int = 0
    lang: Optional[str] = None


@dataclass(frozen=True)
class Match:
    pattern: Pattern
    start: int
    end: int
    text: str
    groups: dict[str, Optional[str]]


def target_vars(template: str) -> list[tuple[str, bool]]:
    """[(variable, optional)] of a target template."""
    return [(m.group(1), m.group(2) is not None) for m in VAR_RE.finditer(template)]


def problems(row: Mapping[str, Any]) -> list[str]:
    """What kg.lint says about one cite_patterns row (empty = fine)."""
    out: list[str] = []
    try:
        regex = re.compile(str(row["pattern"]))
    except re.error as e:
        return [str(row["id"]) + ": pattern does not compile: " + str(e)]
    groups = set(regex.groupindex)
    for name, optional in target_vars(str(row["target"])):
        if name in SELF_VARS:
            if optional:
                out.append(str(row["id"]) + ": " + name + " cannot be optional")
            if row["scope"] != "same_doc":
                out.append(str(row["id"]) + ": " + name + " is for same_doc patterns only")
        elif name in LAW_VARS:
            if LAW_GROUP not in groups:
                out.append(str(row["id"]) + ": " + name + " needs a `law` group")
            if row["scope"] != "cross_doc":
                out.append(str(row["id"]) + ": " + name + " is for cross_doc patterns only")
        elif name not in groups:
            out.append(str(row["id"]) + ": target variable not a named group: " + name)
    return out


def compile_patterns(rows: Sequence[Mapping[str, Any]]) -> list[Pattern]:
    out = []
    for row in rows:
        found = problems(row)
        if found:
            raise ConfigError("kg/cite_patterns.yaml: " + "; ".join(found))
        out.append(
            Pattern(
                id=str(row["id"]),
                source=str(row["source"]),
                regex=re.compile(str(row["pattern"])),
                scope=str(row["scope"]),
                target=str(row["target"]),
                confidence=float(row["confidence"]),
                priority=int(row.get("priority") or 0),
                lang=row.get("lang"),
            )
        )
    return out


def find(text: str, patterns: Sequence[Pattern]) -> list[Match]:
    """Non-overlapping matches of the patterns in the text, in text order."""
    cands = []
    for p in patterns:
        for m in p.regex.finditer(text):
            if m.end() > m.start():
                cands.append(Match(p, m.start(), m.end(), m.group(0), m.groupdict()))
    cands.sort(key=lambda c: (-c.pattern.priority, -(c.end - c.start), c.start, c.pattern.id))
    taken: list[Match] = []
    for c in cands:
        if all(c.end <= t.start or t.end <= c.start for t in taken):
            taken.append(c)
    return sorted(taken, key=lambda c: c.start)


def fill(
    template: str, groups: Mapping[str, Optional[str]], reserved: Mapping[str, str]
) -> Optional[str]:
    """The clause_key of a match; None when a required value is missing (-> ExternalRef)."""
    missing = False

    def one(m: re.Match[str]) -> str:
        nonlocal missing
        name, optional, prefix = m.group(1), m.group(2) is not None, m.group(3) or ""
        value = reserved.get(name) if name in SELF_VARS + LAW_VARS else groups.get(name)
        if value in (None, ""):
            if not optional:
                missing = True
            return ""
        return prefix + str(value) if optional else str(value)

    out = VAR_RE.sub(one, template)
    return None if missing else out

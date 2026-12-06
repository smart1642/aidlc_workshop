"""config/clause_rules.yaml loader (07-parse-ingest-kb.md 4 · 5, D-022 · D-048).

`load_rules()` validates the file against contracts/clause_rules.schema.json (unknown keys are
errors), compiles every regex once and checks that number / scope regexes carry the named group
`label`. The raw bytes are kept: parser_version hashes them (`+rules-{h8}`, D-039).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from re import Pattern
from typing import Any

import yaml

from rqa_common import schemas
from rqa_common.config import bundle_path
from rqa_common.errors import ConfigError, InvalidError

RULES_FILE = "config/clause_rules.yaml"
SCHEMA_FILE = "contracts/clause_rules.schema.json"
METHODS = ("law_kr", "law_cfr", "numbered", "whole")
# Phase 2 (Q06): optional in the file; a version whose method has no rules fails (InvalidError).
OPTIONAL_METHODS = ("outline", "parts_only", "table_rows", "webpage")


def _compile(pattern: str, where: str, *, label: bool = False) -> Pattern[str]:
    try:
        rx = re.compile(pattern)
    except re.error as e:
        raise ConfigError(RULES_FILE + ": bad regex at " + where + ": " + str(e)) from e
    if label and "label" not in rx.groupindex:
        raise ConfigError(RULES_FILE + ": regex at " + where + " needs the named group `label`")
    return rx


@dataclass(frozen=True)
class Marker:
    pattern: Pattern[str]
    own_only: bool = False


@dataclass(frozen=True)
class Style:
    name: str
    pattern: Pattern[str]
    depth: int | None
    sequence: str


@dataclass(frozen=True)
class Override:
    proviso: Pattern[str]
    date: Pattern[str]
    range: Pattern[str]
    article: Pattern[str]
    sub_unit: Pattern[str] | None


@dataclass(frozen=True)
class MethodRules:
    name: str
    key_stability: str
    clause_labels: tuple[Pattern[str], ...] = ()
    context_labels: tuple[Pattern[str], ...] = ()
    scope_markers: tuple[Marker, ...] = ()
    styles: tuple[Style, ...] = ()
    paragraph_label: Pattern[str] | None = None
    max_depth: int = 3
    max_skip: int = 0
    unnumbered_headings: tuple[Pattern[str], ...] = ()
    stop_headings: tuple[Pattern[str], ...] = ()
    effective_override: Override | None = None
    symbols: dict[str, str] = field(default_factory=dict)  # table_rows: symbol -> meaning
    min_markers: int = 2  # outline detection


@dataclass(frozen=True)
class Compared:
    """신구조문 대비표 detection (07 14)."""

    name: Pattern[str]
    article_line: Pattern[str]
    diff_line: Pattern[str]
    min_lines: int


@dataclass(frozen=True)
class Rules:
    raw: bytes  # LF bytes of the file (parser_version h8)
    circled_prefix: str
    replace: tuple[tuple[Pattern[str], str], ...]
    strip_trailing_dot: bool
    deleted: Pattern[str] | None
    table_placeholder: str
    sequences: dict[str, str]
    methods: dict[str, MethodRules] = field(default_factory=dict)
    cleanup: tuple[tuple[Pattern[str], str], ...] = ()
    foreign_ratio_min: float | None = None
    foreign_min_chars: int = 20
    compared: Compared | None = None

    def method(self, name: str) -> MethodRules:
        try:
            return self.methods[name]
        except KeyError:
            raise InvalidError("no clause rules for method " + repr(name)) from None


def _method(name: str, m: schemas.ClauseRulesMethod) -> MethodRules:
    where = "methods." + name
    ov = m.effective_override
    override = None
    if ov is not None:
        override = Override(
            proviso=_compile(ov.proviso, where + ".effective_override.proviso"),
            date=_compile(ov.date, where + ".effective_override.date"),
            range=_compile(ov.range, where + ".effective_override.range"),
            article=_compile(ov.article, where + ".effective_override.article", label=True),
            sub_unit=_compile(ov.sub_unit, where + ".sub_unit") if ov.sub_unit else None,
        )
    return MethodRules(
        name=name,
        key_stability=m.key_stability,
        clause_labels=tuple(
            _compile(p, where + ".clause_labels", label=True) for p in m.clause_labels or ()
        ),
        context_labels=tuple(
            _compile(p, where + ".context_labels") for p in m.context_labels or ()
        ),
        scope_markers=tuple(
            Marker(_compile(mk.pattern, where + ".scope_markers", label=True), bool(mk.own_only))
            for mk in m.scope_markers or ()
        ),
        styles=tuple(
            Style(
                s.name,
                _compile(s.pattern, where + ".styles." + s.name, label=True),
                s.depth,
                s.sequence or "digits",
            )
            for s in m.styles or ()
        ),
        paragraph_label=(
            _compile(m.paragraph_label, where + ".paragraph_label", label=True)
            if m.paragraph_label
            else None
        ),
        max_depth=m.max_depth or 3,
        max_skip=m.max_skip or 0,
        unnumbered_headings=tuple(
            _compile(p, where + ".unnumbered_headings") for p in m.unnumbered_headings or ()
        ),
        stop_headings=tuple(_compile(p, where + ".stop_headings") for p in m.stop_headings or ()),
        effective_override=override,
        symbols=dict(m.symbols or {}),
        min_markers=m.min_markers or 2,
    )


def _schema() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(bundle_path(SCHEMA_FILE).read_text(encoding="utf-8"))
    return data


def parse_rules(raw: bytes) -> Rules:
    """Rules from the YAML bytes: schema check, regex compile, `label` groups."""
    import jsonschema

    text = raw.decode("utf-8").replace("\r\n", "\n")
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise ConfigError("cannot parse " + RULES_FILE + ": " + type(e).__name__) from e
    errors = sorted(
        jsonschema.Draft202012Validator(_schema()).iter_errors(data), key=lambda e: e.path
    )
    if errors:
        first = errors[0]
        where = "/".join(str(p) for p in first.absolute_path) or "(root)"
        raise ConfigError(RULES_FILE + " does not match its schema at " + where, hint=first.message)
    model = schemas.parse(schemas.ClauseRulesFile, data)
    seq = model.sequences
    cleanup = model.cleanup
    cmp = model.compared_table
    methods = {name: _method(name, getattr(model.methods, name)) for name in METHODS}
    for name in OPTIONAL_METHODS:
        m = getattr(model.methods, name)
        if m is not None:
            methods[name] = _method(name, m)
    return Rules(
        raw=text.encode("utf-8"),
        circled_prefix=model.normalize.circled_prefix,
        replace=tuple(
            (_compile(r.pattern, "normalize.replace"), r.repl) for r in model.normalize.replace
        ),
        strip_trailing_dot=bool(model.normalize.strip_trailing_dot),
        deleted=_compile(model.deleted_pattern, "deleted_pattern")
        if model.deleted_pattern
        else None,
        table_placeholder=model.table_placeholder or "[표 {n}]",
        sequences={
            "ko_letters": (seq.ko_letters if seq else None) or "가나다라마바사아자차카타파하",
            "lower_letters": (seq.lower_letters if seq else None) or "abcdefghijklmnopqrstuvwxyz",
            "upper_letters": (seq.upper_letters if seq else None) or "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        },
        methods=methods,
        cleanup=tuple(
            (_compile(r.pattern, "cleanup.replace"), r.repl)
            for r in ((cleanup.replace if cleanup else None) or ())
        ),
        foreign_ratio_min=cleanup.foreign_ratio_min if cleanup else None,
        foreign_min_chars=(cleanup.foreign_min_chars if cleanup else None) or 20,
        compared=Compared(
            name=_compile(cmp.name_pattern, "compared_table.name_pattern"),
            article_line=_compile(cmp.article_line, "compared_table.article_line"),
            diff_line=_compile(cmp.diff_line, "compared_table.diff_line"),
            min_lines=cmp.min_lines,
        )
        if cmp
        else None,
    )


def load_rules(path: Path | None = None) -> Rules:
    """config/clause_rules.yaml from the bundle (or the given path, for tests and the CLI)."""
    target = path or bundle_path(RULES_FILE)
    try:
        raw = target.read_bytes()
    except OSError as e:
        raise ConfigError("cannot read " + RULES_FILE, hint=str(target)) from e
    return parse_rules(raw)

"""config/sources.yaml loader (06-collect-dates.md 3, D-022 · D-028 · D-029 · D-030).

`load_sources()` validates the file with contracts/sources.schema.json (unknown keys are errors),
then runs the loader checks of 3.1: one host in one source only, unique doc_id (case ignored)
and site_code, a `version_of` row points to an existing document row, a document row's
site_code matches its source. `merged()` lays document row -> source row -> defaults
(objects merge leaf by leaf, lists are replaced whole).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from rqa_common.config import bundle_path
from rqa_common.dates import check_rules
from rqa_common.errors import ConfigError

from . import PRODUCT

SOURCES_FILE = "config/sources.yaml"
SCHEMA_FILE = "contracts/sources.schema.json"
AGENCY_GROUPS_FILE = "config/agency_groups.yaml"
DOC_TYPE_TERMS_KEY = "doc_type_terms"
DOMESTIC_SOURCES = frozenset({"LAW", "MFDS"})  # lang default ko (06 6.1)


def merged(*layers: Mapping[str, Any] | None) -> dict[str, Any]:
    """Later layers win. Mappings merge leaf by leaf; lists and scalars are replaced whole."""
    out: dict[str, Any] = {}
    for layer in layers:
        for key, value in (layer or {}).items():
            if isinstance(value, Mapping) and isinstance(out.get(key), Mapping):
                out[key] = merged(out[key], value)
            elif isinstance(value, Mapping):
                out[key] = merged(value)
            else:
                out[key] = list(value) if isinstance(value, list) else value
    return out


def render_user_agent(template: str, version: str, contact: str | None) -> tuple[str, bool]:
    """User-Agent from the committed template (D-028). Returns (value, contact_missing).

    The contact comes only from RQA_COLLECTOR_CONTACT (CDK context collector_contact). Without
    it the value is `rqa-collector/{version}` and the run summary carries a warning.
    """
    contact = (contact or "").strip()
    if not contact:
        return PRODUCT + "/" + version, True
    if any(c in contact for c in "()\r\n"):
        raise ConfigError("collector contact must not contain parentheses or line breaks")
    return template.replace("{version}", version).replace("{contact}", contact), False


@dataclass
class SourcesConfig:
    """A validated sources.yaml."""

    data: dict[str, Any]
    sources: dict[str, dict[str, Any]] = field(default_factory=dict)
    docs_by_site: dict[str, dict[str, Any]] = field(default_factory=dict)
    docs_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    host_source: dict[str, str] = field(default_factory=dict)

    @property
    def defaults(self) -> dict[str, Any]:
        return dict(self.data.get("defaults") or {})

    def source(self, code: str) -> dict[str, Any]:
        try:
            return self.sources[code]
        except KeyError:
            raise ConfigError("source not in sources.yaml: " + repr(code)) from None

    def source_cfg(self, code: str) -> dict[str, Any]:
        """defaults <- source row."""
        return merged(self.defaults, self.source(code))

    def doc_cfg(self, code: str, doc_row: Mapping[str, Any] | None) -> dict[str, Any]:
        """defaults <- source row <- document row."""
        return merged(self.defaults, self.source(code), doc_row)

    def doc(self, doc_id: str) -> dict[str, Any] | None:
        return self.docs_by_id.get(doc_id.lower())

    def matches(self, code: str, site_code: str) -> bool:
        """Does an input site_code belong to this source (site_code_pattern or site_codes)?"""
        row = self.source(code)
        if "site_codes" in row:
            return site_code in row["site_codes"]
        return re.search(row["site_code_pattern"], site_code) is not None

    def check_input(self, rows: Iterable[Mapping[str, str]]) -> None:
        """Input CSV rows: known source, site_code matches it, unique site_code (3.1)."""
        seen: set[str] = set()
        for row in rows:
            code, site = row.get("source", ""), row.get("site_code", "")
            if site in seen:
                raise ConfigError("duplicate site_code in the input: " + site)
            seen.add(site)
            if code not in self.sources:
                raise ConfigError(site + ": source " + repr(code) + " not in sources.yaml")
            if not self.matches(code, site):
                raise ConfigError(site + ": does not match source " + code + " in sources.yaml")


def _schema_errors(data: Any, schema_path: Path) -> list[str]:
    import jsonschema  # collect group; only the loader needs it

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
    errors = sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path))
    return ["/".join(str(p) for p in e.absolute_path) + ": " + e.message for e in errors]


def validate(data: Any, *, schema_path: Path | None = None) -> SourcesConfig:
    """Schema check + loader checks. Any problem raises ConfigError listing every message."""
    errors = _schema_errors(data, schema_path or bundle_path(SCHEMA_FILE))
    if errors:
        raise ConfigError("sources.yaml does not match its schema", hint="; ".join(errors)[:900])
    cfg = SourcesConfig(data=data)
    problems: list[str] = []
    for row in data["sources"]:
        code = row["source"]
        if code in cfg.sources:
            problems.append("source listed twice: " + code)
        cfg.sources[code] = row
        for host in row["allowed_domains"]:
            other = cfg.host_source.setdefault(host, code)
            if other != code:
                problems.append("host " + host + " is in sources " + other + " and " + code)
    for doc in data.get("docs") or []:
        key = doc["doc_id"].lower()
        if key in cfg.docs_by_id:
            problems.append("doc_id listed twice (case ignored): " + doc["doc_id"])
        if doc["site_code"] in cfg.docs_by_site:
            problems.append("site_code listed twice: " + doc["site_code"])
        cfg.docs_by_id[key] = doc
        cfg.docs_by_site[doc["site_code"]] = doc
        if doc["source"] not in cfg.sources:
            problems.append(doc["doc_id"] + ": source " + doc["source"] + " not in sources")
        elif not cfg.matches(doc["source"], doc["site_code"]):
            problems.append(doc["doc_id"] + ": site_code does not match source " + doc["source"])
    for row in [*data["sources"], *(data.get("docs") or [])]:
        try:  # 10.4: regexes compile with the group `date`, selectors in the supported subset
            check_rules(row.get("date_rules"))
        except ConfigError as e:
            problems.append(str(row.get("doc_id") or row["source"]) + ": " + e.message)
    for doc in data.get("docs") or []:
        parent = doc.get("version_of")
        if parent is not None:
            target = cfg.docs_by_id.get(parent.lower())
            if target is None:
                problems.append(doc["doc_id"] + ": version_of " + parent + " has no document row")
            elif (
                target.get("kind", "regulation") != "regulation"
                or target["source"] != doc["source"]
            ):
                problems.append(doc["doc_id"] + ": version_of must point to a regulation row")
    if problems:
        raise ConfigError("sources.yaml loader check failed", hint="; ".join(problems)[:900])
    return cfg


def load_sources(path: Path | None = None, *, schema_path: Path | None = None) -> SourcesConfig:
    """Read and check config/sources.yaml (the bundle copy in Lambda)."""
    path = path or bundle_path(SOURCES_FILE)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise ConfigError("cannot read " + path.name + ": " + str(e)[:200]) from None
    return validate(data, schema_path=schema_path)


def load_agency_groups(cfg: SourcesConfig, path: Path | None = None) -> dict[str, list[str]]:
    """config/agency_groups.yaml: group -> source codes, every code in sources.yaml (D-030)."""
    path = path or bundle_path(AGENCY_GROUPS_FILE)
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, Mapping):
        raise ConfigError(path.name + ": must map group names to lists of sources")
    groups: dict[str, list[str]] = {}
    for name, codes in data.items():
        if name == DOC_TYPE_TERMS_KEY:  # search_clauses words, not a group (P06)
            continue
        if not isinstance(codes, Sequence) or isinstance(codes, str) or not codes:
            raise ConfigError(path.name + ": group " + str(name) + " needs a list of sources")
        unknown = [c for c in codes if c not in cfg.sources]
        if unknown:
            raise ConfigError(path.name + ": unknown sources " + ", ".join(map(str, unknown)))
        groups[str(name)] = [str(c) for c in codes]
    return groups

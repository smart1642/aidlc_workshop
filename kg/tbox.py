"""The TBox and its graph map (08-graph.md 7 · 8.1, KG-05 · KG-07, Q10 U1).

`load()` reads the four YAML files of kg/ (kg_schema · reg_vocab · topics · cite_patterns) and an
optional `kg/presence.json` dict, checks each against kg/schema/*.schema.json (kg/schema_check.py:
Glue has no jsonschema) and returns a `TBox`. A broken file is a ConfigError (the whole run fails,
08 11.1). The files are read as package data (`pkgutil.get_data`), so the same call works from the
repo, a Lambda / container bundle and the Glue zip of `--extra-py-files`.

What the TBox gives (used by the router map, `describe_graph` / `find_anchor` / `traverse` of Q13
and the abox-load gate):
- `summary()` — the map: enabled labels and edges whose presence count is above 0, with the real
  property names only; `draft` edges are never counted (presence `edges` already leaves them out).
- `label_card(label)` · `routes(from_label, to_label)` · `match_terms(text)` · `id_for(label, ...)`.
- `NOT_CONFIRMED` — "not confirmed by this graph lookup", never "does not exist".
The model never makes IDs or SQL: IDs come from idRule here (= kg/ids.py, tested) and SQL from
kg/graph_sql.py. Python 3.9 syntax.
"""

from __future__ import annotations

import functools
import json
import pkgutil
import re
import unicodedata
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Union

from kg import ids as kid
from kg import schema_check
from rqa_common.errors import ConfigError, InvalidError

NOT_CONFIRMED = "이번 그래프 조회로는 확인되지 않음"
FILES = {
    "kg_schema": "kg_schema.yaml",
    "reg_vocab": "reg_vocab.yaml",
    "topics": "topics.yaml",
    "cite_patterns": "cite_patterns.yaml",
}
PRESENCE_SCHEMA = "presence"
PARTIAL_SOURCES = "일부 기관 조항에만"
ID_VAR_RE = re.compile(r"\{([a-z_]+)\}")
TYPE_RE = re.compile(r"^(str|int|num|bool|date|list|enum\(([a-z_]+)\))(\?)?$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
OUT = "out"
IN = "in"

Step = tuple[str, str, str]  # (edge label, out | in, label arrived at)
Path_ = list[Step]


def _read(name: str, base: Optional[Path]) -> bytes:
    if base is not None:
        try:
            return (base / name).read_bytes()
        except OSError as e:
            raise ConfigError("cannot read kg/" + name + ": " + str(e)) from e
    data = pkgutil.get_data("kg", name)
    if data is None:  # pragma: no cover - a loader without get_data
        raise ConfigError("cannot read kg/" + name + " from the package")
    return data


def _yaml(name: str, base: Optional[Path]) -> Any:
    import yaml

    try:
        return yaml.safe_load(_read(name, base).decode("utf-8"))
    except yaml.YAMLError as e:
        raise ConfigError("kg/" + name + " is not valid YAML: " + str(e)) from e


def schema(name: str, base: Optional[Path] = None) -> dict[str, Any]:
    """kg/schema/{name}.schema.json (refused when it asks for keywords the checker lacks)."""
    try:
        data = json.loads(_read("schema/" + name + ".schema.json", base).decode("utf-8"))
    except ValueError as e:
        raise ConfigError("kg/schema/" + name + ".schema.json is not JSON: " + str(e)) from e
    schema_check.check_schema(data)
    out: dict[str, Any] = data
    return out


def check_presence(presence: Mapping[str, Any], base: Optional[Path] = None) -> dict[str, Any]:
    schema_check.validate(dict(presence), schema(PRESENCE_SCHEMA, base), "kg/presence.json")
    return dict(presence)


def parse_type(spec: str) -> tuple[str, Optional[str], bool]:
    """`"enum(window_state)?"` -> ("enum", "window_state", True)."""
    m = TYPE_RE.match(spec)
    if not m:
        raise ConfigError("unknown TBox type: " + repr(spec))
    kind = "enum" if m.group(2) else m.group(1)
    return kind, m.group(2), bool(m.group(3))


def value_ok(value: Any, spec: str, enums: Mapping[str, Sequence[str]]) -> bool:
    """Does a props value fit the TBox type (`?` = may be absent or null)?"""
    kind, enum_name, optional = parse_type(spec)
    if value is None:
        return optional
    if kind == "str":
        return isinstance(value, str)
    if kind == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "num":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "date":
        return isinstance(value, str) and bool(DATE_RE.match(value))
    if kind == "list":
        return isinstance(value, list)
    return value in enums.get(enum_name or "", ())


def normalize_term(text: str) -> str:
    """NFKC, lower case, runs of whitespace to one space (08 8.1 `match_terms`)."""
    return " ".join(unicodedata.normalize("NFKC", text).lower().split())


def _is_latin(alias: str) -> bool:
    return all(ord(ch) < 0x3000 for ch in alias)


@dataclass
class TBox:
    kg_schema: dict[str, Any]
    reg_vocab: list[dict[str, Any]]
    topics: list[dict[str, Any]]
    cite_patterns: list[dict[str, Any]]
    presence: Optional[dict[str, Any]] = None
    _terms: list[tuple[str, re.Pattern[str], str, str]] = field(default_factory=list, repr=False)

    # --- lookups ----------------------------------------------------------------------------

    @property
    def defaults(self) -> dict[str, int]:
        return dict(self.kg_schema["defaults"])

    @property
    def enums(self) -> dict[str, list[str]]:
        return dict(self.kg_schema["enums"])

    @property
    def nodes(self) -> dict[str, dict[str, Any]]:
        return dict(self.kg_schema["nodes"])

    @property
    def edges(self) -> dict[str, dict[str, Any]]:
        return dict(self.kg_schema["edges"])

    def node(self, label: str) -> dict[str, Any]:
        spec = self.kg_schema["nodes"].get(label)
        if spec is None:
            raise InvalidError("unknown node label: " + repr(label), hint="label")
        out: dict[str, Any] = spec
        return out

    def edge(self, label: str) -> dict[str, Any]:
        spec = self.kg_schema["edges"].get(label)
        if spec is None:
            raise InvalidError("unknown edge label: " + repr(label), hint="rel_types")
        out: dict[str, Any] = spec
        return out

    def topic_ids(self) -> list[str]:
        return [str(t["id"]) for t in self.topics]

    def topic(self, slug: str) -> dict[str, Any]:
        for t in self.topics:
            if t["id"] == slug:
                return t
        raise InvalidError("unknown topic: " + repr(slug))

    def agency_vocab(self) -> dict[str, dict[str, Any]]:
        """{agency code: vocab row} of the `agency` rows."""
        return {str(v["node"]).split(":", 1)[1]: v for v in self.reg_vocab if v["kind"] == "agency"}

    def regulation_vocab(self) -> dict[str, str]:
        """{normalized alias: doc_id} of the `regulation` rows (cite pattern `law` group)."""
        out: dict[str, str] = {}
        for v in self.reg_vocab:
            if v["kind"] != "regulation":
                continue
            doc_id = str(v["node"]).split(":", 1)[1]
            for alias in [*v["aliases"], *v["pref"].values()]:
                out[normalize_term(str(alias))] = doc_id
        return out

    # --- presence -------------------------------------------------------------------------------

    def _count(self, kind: str, label: str) -> int:
        return int(((self.presence or {}).get(kind) or {}).get(label, 0))

    def node_visible(self, label: str) -> bool:
        spec = self.kg_schema["nodes"].get(label)
        return bool(spec and spec["enabled"] and self._count("nodes", label) > 0)

    def edge_visible(self, label: str) -> bool:
        spec = self.kg_schema["edges"].get(label)
        if not spec or not spec["enabled"] or self._count("edges", label) <= 0:
            return False
        return any(self.node_visible(x) for x in spec["from"]) and any(
            self.node_visible(x) for x in spec["to"]
        )

    def real_props(self, label: str) -> list[str]:
        """Property names that have values (presence `props`), in TBox order."""
        have = set(((self.presence or {}).get("props") or {}).get(label) or [])
        return [p for p in self.node(label)["props"] if p in have]

    def partial_sources(self, label: str) -> Optional[list[str]]:
        """Sources with edges when some source has none (else None)."""
        per = ((self.presence or {}).get("edges_by_source") or {}).get(label) or {}
        with_edges = sorted(s for s, n in per.items() if n > 0)
        if with_edges and len(with_edges) < len(per):
            return with_edges
        return None

    # --- the map (08 8.1) -----------------------------------------------------------------------

    def summary(self) -> str:
        """Router map: visible labels and edges, real property names, partial-source notes."""
        lines = ["[graph map] " + self._stamp()]
        nodes = [x for x in self.kg_schema["nodes"] if self.node_visible(x)]
        if not nodes:
            return lines[0] + "\n- " + NOT_CONFIRMED
        lines.append("nodes:")
        for label in nodes:
            spec = self.kg_schema["nodes"][label]
            props = self.real_props(label)
            line = "- " + label + " (" + spec["meaning"] + ")"
            if props:
                line += " props: " + ", ".join(props)
            lines.append(line)
        edges = [x for x in self.kg_schema["edges"] if self.edge_visible(x)]
        if edges:
            lines.append("edges:")
        for label in edges:
            spec = self.kg_schema["edges"][label]
            src = "|".join(x for x in spec["from"] if self.node_visible(x))
            dst = "|".join(x for x in spec["to"] if self.node_visible(x))
            line = "- " + src + " -" + label + "-> " + dst + ": " + spec["meaning"]
            partial = self.partial_sources(label)
            if partial:
                line += " (" + PARTIAL_SOURCES + ": " + ", ".join(partial) + ")"
            lines.append(line)
        return "\n".join(lines)

    def _stamp(self) -> str:
        p = self.presence or {}
        return "presence " + str(p.get("run_id") or "-") + " " + str(p.get("generated_at") or "-")

    def label_card(self, label: str) -> dict[str, Any]:
        """Properties, edges, meaning and time rule of one label (`describe_graph`)."""
        spec = self.node(label)
        out_edges = []
        in_edges = []
        for name, e in self.kg_schema["edges"].items():
            if not self.edge_visible(name):
                continue
            if label in e["from"]:
                out_edges.append({"edge": name, "to": list(e["to"]), "asOf": e["asOf"]})
            if label in e["to"]:
                in_edges.append({"edge": name, "from": list(e["from"]), "asOf": e["asOf"]})
        time = spec["time"]
        return {
            "label": label,
            "meaning": spec["meaning"],
            "use": list(spec["use"]),
            "enabled": bool(spec["enabled"]),
            "count": self._count("nodes", label),
            "props": self.real_props(label),
            "time": "timeless" if time is None else "valid_from <= as_of < valid_to",
            "edges_out": out_edges,
            "edges_in": in_edges,
        }

    def routes(self, from_label: str, to_label: str) -> list[Path_]:
        """Label paths of hopLimit or fewer steps over visible edges, breadth first. A middle label
        needs `transit` in `use` and the leaving edge's presence `degree_max` at or under
        transitMaxDegree (Agency / Topic have no transit, D-103)."""
        self.node(from_label)
        self.node(to_label)
        hop_limit = int(self.defaults["hopLimit"])
        max_degree = int(self.defaults["transitMaxDegree"])
        degree = (self.presence or {}).get("degree_max") or {}
        steps: list[tuple[str, str, str, str]] = []  # (from label, edge, dir, to label)
        for name, e in self.kg_schema["edges"].items():
            if not self.edge_visible(name):
                continue
            for a in e["from"]:
                for b in e["to"]:
                    if self.node_visible(a) and self.node_visible(b):
                        steps.append((a, name, OUT, b))
                        steps.append((b, name, IN, a))
        found: list[Path_] = []
        queue: deque[tuple[str, Path_]] = deque([(from_label, [])])
        while queue:
            here, path = queue.popleft()
            if len(path) >= hop_limit:
                continue
            for a, name, direction, b in steps:
                if a != here:
                    continue
                if path:  # leaving a middle label
                    if "transit" not in self.node(here)["use"]:
                        continue
                    deg = (degree.get(name) or {}).get(direction)
                    if deg is not None and int(deg) > max_degree:
                        continue
                visited = {from_label} | {s[2] for s in path}
                step = (name, direction, b)
                if b == to_label:
                    found.append([*path, step])
                    continue
                if b in visited:
                    continue
                queue.append((b, [*path, step]))
        found.sort(key=lambda p: (len(p), p))
        return found

    # --- terms (08 8.1 match_terms) -------------------------------------------------------------

    def _term_patterns(self) -> list[tuple[str, re.Pattern[str], str, str]]:
        if not self._terms:
            rows = []
            for v in self.reg_vocab:
                target = str(v.get("node") or v.get("value"))
                for alias in v["aliases"]:
                    norm = normalize_term(str(alias))
                    body = re.escape(norm)
                    if _is_latin(norm):
                        body = r"(?<![a-z0-9])" + body + r"(?![a-z0-9])"
                    rows.append((norm, re.compile(body), str(v["id"]), target))
            rows.sort(key=lambda r: (-len(r[0]), r[0]))
            self._terms = rows
        return self._terms

    def match_terms(self, text: str) -> list[tuple[str, str]]:
        """(vocab id, node ID or doc_type value) found in the text, longest alias first, in text
        order; Latin aliases on word boundaries, Hangul ones as substrings."""
        norm = normalize_term(text)
        taken: list[tuple[int, int]] = []
        hits: list[tuple[int, str, str]] = []
        for _alias, pattern, vocab_id, target in self._term_patterns():
            for m in pattern.finditer(norm):
                if any(m.start() < e and s < m.end() for s, e in taken):
                    continue
                taken.append((m.start(), m.end()))
                hits.append((m.start(), vocab_id, target))
        out: list[tuple[str, str]] = []
        for _, vocab_id, target in sorted(hits):
            if (vocab_id, target) not in out:
                out.append((vocab_id, target))
        return out

    # --- IDs (08 8.1 id_for) --------------------------------------------------------------------

    def id_for(self, label: str, **fields: Any) -> str:
        """The idRule of the label filled from fields. `hash` may come as `citation` (+
        `src_doc_id`) for ExternalRef. The result equals kg/ids.py (kg/tests/test_tbox.py)."""
        rule = str(self.node(label)["idRule"])
        if "hash" in ID_VAR_RE.findall(rule) and "hash" not in fields:
            if "citation" not in fields:
                raise InvalidError("id_for(" + label + ") needs hash or citation")
            fields["hash"] = kid.external_ref_hash(
                str(fields["citation"]), fields.get("src_doc_id")
            )

        def fill(m: re.Match[str]) -> str:
            name = m.group(1)
            value = fields.get(name)
            if value in (None, ""):
                raise InvalidError("id_for(" + label + ") needs " + name)
            return str(value)

        return unicodedata.normalize("NFC", ID_VAR_RE.sub(fill, rule))


def load(path: Union[str, Path, None] = None, presence: Optional[Mapping[str, Any]] = None) -> TBox:
    """The four YAML files of kg/ (or of `path`) + the presence dict, each schema-checked."""
    base = Path(path) if path is not None else None
    data: dict[str, Any] = {}
    for key, name in FILES.items():
        value = _yaml(name, base)
        schema_check.validate(value, schema(key, base), "kg/" + name)
        data[key] = value
    checked = check_presence(presence, base) if presence is not None else None
    return TBox(
        kg_schema=data["kg_schema"],
        reg_vocab=list(data["reg_vocab"]),
        topics=list(data["topics"]),
        cite_patterns=list(data["cite_patterns"]),
        presence=checked,
    )


@functools.lru_cache(maxsize=1)
def bundled() -> TBox:
    """The packaged TBox without presence, read once per process (the tools' default)."""
    return load()

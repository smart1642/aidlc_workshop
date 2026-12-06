"""Clause numbers in free text (03-architecture.md 5, 09-retrieval-agent.md 2.1 step 4, D-060).

`extract_codes(text)` finds clause numbers (`제12조의2`, `§ 211.68`, `3.1.2`) in a question and
returns them normalized the way clause keys are (`07-parse-ingest-kb.md` 5 rules 1-4), so the
search tool can match `meta.clause.number`. The regexes are not listed here: they are the
`clause_labels` of `config/clause_rules.yaml` (methods `law_kr`, `law_cfr`) and its `numbered`
style `dotted`, unanchored for running text. Q10 adds `kg/cite_patterns.yaml`.

Q11 (D-060 · D-075 · D-082 · D-130): the dot syntax of `codes` (`211.100(a)` -> `211.100.a`, only
in `meta.clause.codes` and the KB sidecar `codes`, never in IDs), `clause_codes(number)` (the
stored values: the code and its upper prefixes), `query_codes(text)` (the values a question looks
for) and `dup_group(title)` (the sidecar key that near-duplicate folding compares). Python 3.9
syntax: curated-build in Glue fills the same values with these functions.
"""

from __future__ import annotations

import functools
import hashlib
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from re import Pattern
from typing import Any, Optional

from rqa_common.config import bundle_path
from rqa_common.errors import ConfigError

RULES_FILE = "config/clause_rules.yaml"
# Methods whose clause labels are clause numbers people type (numbered paragraphs come from the
# `dotted` style only: `1.` alone is too common in prose).
LABEL_METHODS = ("law_kr", "law_cfr")
DOTTED_STYLE = "dotted"
CIRCLED = {chr(0x2460 + i): i + 1 for i in range(20)}  # ① .. ⑳
_WS_RE = re.compile(r"\s+")
# Running text: a number must not continue a longer number or word.
_BEFORE = r"(?<![0-9A-Za-z.§])"
_AFTER = r"(?![0-9])"
_PAREN_RE = re.compile(r"\(([^()]+)\)")
_DOTS_RE = re.compile(r"\.{2,}")
_KR_ARTICLE_RE = re.compile(r"^(제\d+조(?:의\d+)?)")
# ICH guideline code in a title (`ICH Q7`, `ICH-Q9(R1)`, `ICH E6 (R2)`): one correspondence key.
_ICH_RE = re.compile(r"\bICH\s*[-_]?\s*([QSEM]\s*\d+[A-Z]?(?:\s*\(R\d+\))?)", re.IGNORECASE)
DUP_TITLE_MIN = 4  # a shorter normalized title is no correspondence key


@dataclass(frozen=True)
class CodeRules:
    patterns: tuple[Pattern[str], ...]
    circled_prefix: str
    replace: tuple[tuple[Pattern[str], str], ...]
    strip_trailing_dot: bool


def _unanchor(pattern: str) -> str:
    body = pattern[1:] if pattern.startswith("^") else pattern
    cut = body.rfind("(?=")
    if cut > 0 and body.endswith(")"):  # a trailing lookahead ends a label at a line end
        body = body[:cut]
    return _BEFORE + body + _AFTER


def parse_code_rules(data: Any) -> CodeRules:
    """The parts of clause_rules.yaml that `codes` needs (ConfigError when they are missing)."""
    if not isinstance(data, Mapping):
        raise ConfigError(RULES_FILE + " must be a mapping")
    normalize = data.get("normalize")
    methods = data.get("methods")
    if not isinstance(normalize, Mapping) or not isinstance(methods, Mapping):
        raise ConfigError(RULES_FILE + " needs `normalize` and `methods`")
    raw: list[str] = []
    for name in LABEL_METHODS:
        method = methods.get(name)
        if not isinstance(method, Mapping):
            raise ConfigError(RULES_FILE + ": method " + name + " is missing")
        raw.extend(str(p) for p in method.get("clause_labels") or [])
    numbered = methods.get("numbered")
    styles: Sequence[Any] = numbered.get("styles") or [] if isinstance(numbered, Mapping) else []
    raw.extend(
        str(s["pattern"])
        for s in styles
        if isinstance(s, Mapping) and s.get("name") == DOTTED_STYLE and "pattern" in s
    )
    if not raw:
        raise ConfigError(RULES_FILE + ": no clause label patterns for codes")
    try:
        patterns = tuple(re.compile(_unanchor(p)) for p in raw)
        replace = tuple(
            (re.compile(str(r["pattern"])), str(r["repl"])) for r in normalize.get("replace") or []
        )
    except (re.error, KeyError, TypeError) as e:
        raise ConfigError(RULES_FILE + ": bad pattern for codes: " + str(e)) from e
    for p in patterns:
        if "label" not in p.groupindex:
            raise ConfigError(RULES_FILE + ": clause label pattern without group `label`")
    return CodeRules(
        patterns=patterns,
        circled_prefix=str(normalize.get("circled_prefix") or "c"),
        replace=replace,
        strip_trailing_dot=bool(normalize.get("strip_trailing_dot", True)),
    )


@functools.lru_cache(maxsize=4)
def _load(path: str) -> CodeRules:
    try:
        import yaml

        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise ConfigError("cannot read " + RULES_FILE, hint=path) from e
    except ImportError as e:  # pragma: no cover - depends on the installed extra
        raise ConfigError("PyYAML is not installed", hint="install rqa-common[yaml]") from e
    return parse_code_rules(data)


def load_code_rules(path: Optional[Path] = None) -> CodeRules:
    return _load(str(path or bundle_path(RULES_FILE)))


def normalize_code(raw: str, rules: Optional[CodeRules] = None) -> str:
    """Clause-key rules 1-4 (`12 조` -> `제12조`, `§ 211.68` -> `211.68`)."""
    r = rules or load_code_rules()
    text = "".join(r.circled_prefix + str(CIRCLED[ch]) if ch in CIRCLED else ch for ch in raw)
    text = _WS_RE.sub("", unicodedata.normalize("NFKC", text.strip()))
    for rx, repl in r.replace:
        text = rx.sub(repl, text)
    if r.strip_trailing_dot and len(text) > 1 and text.endswith("."):
        text = text[:-1]
    return unicodedata.normalize("NFC", text)


def extract_codes(text: str, rules: Optional[CodeRules] = None) -> list[str]:
    """Clause numbers in `text`, normalized, unique, in order of first appearance."""
    r = rules or load_code_rules()
    found: list[tuple[int, str]] = []
    for pattern in r.patterns:
        for m in pattern.finditer(text):
            found.append((m.start("label"), normalize_code(m.group("label"), r)))
    out: list[str] = []
    for _, code in sorted(found, key=lambda item: item[0]):
        if code and code not in out:
            out.append(code)
    return out


def dotted(code: str) -> str:
    """Dot syntax of a normalized code: `211.100(a)(1)` -> `211.100.a.1`. Codes without
    parentheses stay as they are (`제12조의2`, `3.1.2`)."""
    text = _PAREN_RE.sub(lambda m: "." + m.group(1).strip(), code.strip())
    return _DOTS_RE.sub(".", text).strip(".")


def clause_codes(number: Optional[str], rules: Optional[CodeRules] = None) -> list[str]:
    """`meta.clause.codes` / sidecar `codes` of one clause number: the dotted code first, then its
    upper prefixes (`211.100.a` -> `211.100`, `211`; `제12조의2제1항` -> `제12조의2`). Empty
    for a clause without a number."""
    if not number or not number.strip():
        return []
    code = dotted(normalize_code(number, rules))
    if not code:
        return []
    out = [code]
    parts = code.split(".")
    for i in range(len(parts) - 1, 0, -1):
        out.append(".".join(parts[:i]))
    m = _KR_ARTICLE_RE.match(code)
    if m:
        out.append(m.group(1))
    return list(dict.fromkeys(c for c in out if c))


def query_codes(text: str, rules: Optional[CodeRules] = None) -> list[str]:
    """The dotted codes a question names (`extract_codes` + `dotted`). A clause matches when one
    of these is in its `codes` (which hold the upper prefixes, so `211.100` finds `211.100(a)`)."""
    return list(dict.fromkeys(dotted(c) for c in extract_codes(text, rules) if dotted(c)))


def dup_group(title: Optional[str]) -> Optional[str]:
    """Sidecar `dup_group` of a document (D-082 start rule): `ich:<code>` when the title names an
    ICH guideline, otherwise `title:<sha256 of the normalized title, 16 hex>`; None for a missing
    or too short title. Folding also needs the same language and the same clause path."""
    if not title:
        return None
    text = unicodedata.normalize("NFKC", title)
    m = _ICH_RE.search(text)
    if m:
        return "ich:" + _WS_RE.sub("", m.group(1)).upper()
    norm = _WS_RE.sub(" ", text.casefold()).strip()
    if len(norm) < DUP_TITLE_MIN:
        return None
    return "title:" + hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def clear_cache() -> None:
    _load.cache_clear()

"""Text normalization and evidence blocks (09-retrieval-agent.md 4 · 5.1 · 12, GR-31, D-062).

- `norm`: NFKC -> line-end hyphen joins removed -> whitespace runs to one space -> quotes and
  dashes unified -> `<evidence` / `</evidence` neutralized -> trimmed. Citation check (5.1 step 3)
  and the golden check of P08 use the same function.
- `neutralize`: only the strings `<evidence` and `</evidence` are changed (the angle bracket to a
  full-width one), so quotes from the text still match after `norm`.
- `evidence_block`: tool results and evidence go to a model only inside
  `<evidence-{suffix} id="…" trust="…">` with a random suffix per request.
"""

from __future__ import annotations

import html
import re
import secrets
import unicodedata
from collections.abc import Mapping
from html.parser import HTMLParser
from typing import Any

_HYPHEN_JOIN_RE = re.compile(r"(\w)-\s*\n\s*(\w)")
_WS_RE = re.compile(r"\s+")
_QUOTES = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201a": "'",
        "\u201b": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u00ab": '"',
        "\u00bb": '"',
        "\u300c": '"',
        "\u300d": '"',
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2015": "-",
        "\u2212": "-",
    }
)
_EVIDENCE_RE = re.compile(r"<(/?)(evidence)", re.IGNORECASE)
HANGUL_KO_RATIO = 0.3


def neutralize(text: str) -> str:
    """`<evidence` / `</evidence` -> full-width less-than (nothing else changes)."""
    return _EVIDENCE_RE.sub(lambda m: "\uff1c" + m.group(1) + m.group(2), text)


def norm(text: str) -> str:
    out = unicodedata.normalize("NFKC", text)
    out = _HYPHEN_JOIN_RE.sub(r"\1\2", out)
    out = _WS_RE.sub(" ", out)
    out = out.translate(_QUOTES)
    out = neutralize(out)
    return out.strip()


class _Cells(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def html_text(text_html: str) -> str:
    """Text of an html fragment with one space at every tag (cell borders)."""
    parser = _Cells()
    parser.feed(text_html)
    parser.close()
    return "".join(parser.parts)


def answer_lang(question: str) -> str:
    """`ko` when Hangul syllables are 30 % or more of the letters, else `en` (09 4)."""
    letters = [ch for ch in question if ch.isalpha()]
    if not letters:
        return "ko"
    hangul = sum(1 for ch in letters if "가" <= ch <= "힣")
    return "ko" if hangul / len(letters) >= HANGUL_KO_RATIO else "en"


def new_suffix() -> str:
    """Random tag suffix for one request (a forged closing tag cannot guess it)."""
    return secrets.token_hex(4)


def evidence_block(
    suffix: str, ident: str, trust: str, fields: Mapping[str, Any], body: str
) -> str:
    """One evidence block: display fields as `key: value` lines, then the neutralized body."""
    tag = "evidence-" + suffix
    lines = [
        "<"
        + tag
        + ' id="'
        + html.escape(ident, quote=True)
        + '" trust="'
        + html.escape(trust, quote=True)
        + '">'
    ]
    for key, value in fields.items():
        if value is None or value == "" or value == []:
            continue
        shown = " > ".join(value) if isinstance(value, list) else str(value)
        lines.append(key + ": " + neutralize(shown))
    lines.append(neutralize(body))
    lines.append("</" + tag + ">")
    return "\n".join(lines)

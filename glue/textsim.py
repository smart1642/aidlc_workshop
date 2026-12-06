"""Clause text similarity of GR-03 and Map B (08-graph.md 4.4, 07-parse-ingest-kb.md 16, D-048).

`jaccard(a, b)`: NFKC, every whitespace removed, then the Jaccard index of the character 3-gram
sets. Computed in code (never by a model). A text shorter than 3 characters is one gram; two empty
texts are equal (1.0), one empty text against a non-empty one is 0.0. `same_text` is the
normalized equality the comparison uses for "only the number changed". Python 3.9 syntax (Glue).
"""

from __future__ import annotations

import re
import unicodedata

GRAM = 3
_SPACE_RE = re.compile(r"\s+")


def normalize(text: str) -> str:
    """NFKC with every whitespace removed."""
    return _SPACE_RE.sub("", unicodedata.normalize("NFKC", text or ""))


def grams(text: str, n: int = GRAM) -> frozenset[str]:
    """Character n-grams of the normalized text (the whole text when shorter than n)."""
    s = normalize(text)
    if not s:
        return frozenset()
    if len(s) < n:
        return frozenset([s])
    return frozenset(s[i : i + n] for i in range(len(s) - n + 1))


def jaccard_grams(a: frozenset[str], b: frozenset[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def jaccard(a: str, b: str) -> float:
    """3-gram Jaccard of two texts, rounded to 4 places (the value stored in `props.sim`)."""
    return round(jaccard_grams(grams(a), grams(b)), 4)


def same_text(a: str, b: str) -> bool:
    """Equal after NFKC and whitespace removal."""
    return normalize(a) == normalize(b)

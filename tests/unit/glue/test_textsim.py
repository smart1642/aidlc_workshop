"""glue/textsim.py: the GR-03 / Map B similarity (08-graph.md 4.4, D-048)."""

from __future__ import annotations

import pytest

from glue import textsim

pytestmark = pytest.mark.py39


def test_normalize_and_grams() -> None:
    assert textsim.normalize(" \uff21 b\tc\n") == "Abc"  # NFKC + no whitespace
    assert textsim.grams("abcd") == frozenset({"abc", "bcd"})
    assert textsim.grams("ab") == frozenset({"ab"})
    assert textsim.grams("  ") == frozenset()


def test_jaccard_values() -> None:
    assert textsim.jaccard("제조 기록", "제조기록") == 1.0
    assert textsim.jaccard("abcd", "abce") == round(1 / 3, 4)
    assert textsim.jaccard("", "") == 1.0
    assert textsim.jaccard("", "abc") == 0.0
    assert textsim.jaccard("abc", "xyz") == 0.0
    assert textsim.jaccard_grams(frozenset({"a"}), frozenset()) == 0.0


def test_same_text() -> None:
    assert textsim.same_text("제 1 조", "제1조")
    assert not textsim.same_text("제1조", "제2조")
    assert textsim.same_text("", "")

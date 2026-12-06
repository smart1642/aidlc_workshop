"""kg/cite.py: citation matching and target filling (08-graph.md 7.4)."""

from __future__ import annotations

import pytest

from kg import cite, tbox
from rqa_common.errors import ConfigError

pytestmark = pytest.mark.py39


@pytest.fixture(scope="module")
def patterns() -> list[cite.Pattern]:
    return cite.compile_patterns(tbox.load().cite_patterns)


def by_source(patterns: list[cite.Pattern], source: str) -> list[cite.Pattern]:
    return [p for p in patterns if p.source == source]


def test_cfr_section_with_and_without_paragraph(patterns: list[cite.Pattern]) -> None:
    found = cite.find("See § 211.100(a) and §211.192.", by_source(patterns, "FDA"))
    assert [m.text for m in found] == ["§ 211.100(a)", "§211.192"]
    keys = [cite.fill(m.pattern.target, m.groups, {}) for m in found]
    assert keys == ["FDA/21CFR211/211.100(a)", "FDA/21CFR211/211.192"]


def test_named_law_wins_over_the_same_doc_pattern(patterns: list[cite.Pattern]) -> None:
    found = cite.find("「약사법」 제31조의2 및 제5조에 따른다", by_source(patterns, "MFDS"))
    assert [(m.pattern.id, m.text) for m in found] == [
        ("kr_named_law_jo_mfds", "「약사법」 제31조의2"),
        ("kr_jo_same_doc", "제5조"),
    ]
    law = found[0]
    assert law.groups["law"] == "약사법"
    reserved = {"law_source": "LAW", "law_doc_id": "LAW-PHARM-ACT"}
    assert cite.fill(law.pattern.target, law.groups, reserved) == "LAW/LAW-PHARM-ACT/제31조의2"
    same = found[1]
    reserved = {"self_source": "MFDS", "self_doc_id": "KGT-A"}
    assert cite.fill(same.pattern.target, same.groups, reserved) == "MFDS/KGT-A/제5조"


def test_unresolved_reserved_variable_gives_no_target(patterns: list[cite.Pattern]) -> None:
    m = cite.find("의료기기법 제2조", by_source(patterns, "LAW"))[0]
    assert m.groups["law"] == "의료기기법"
    assert cite.fill(m.pattern.target, m.groups, {}) is None


def test_relative_citation_with_a_space_is_not_a_named_law(patterns: list[cite.Pattern]) -> None:
    found = cite.find("같은 법 제2조", by_source(patterns, "LAW"))
    assert [m.pattern.id for m in found] == ["kr_jo_same_doc_law"]


def test_no_match_and_other_sources(patterns: list[cite.Pattern]) -> None:
    assert cite.find("no citation here", patterns) == []
    assert cite.find("제5조", by_source(patterns, "FDA")) == []


def test_compile_refuses_a_broken_row() -> None:
    row = {"id": "x", "source": "FDA", "pattern": "(", "scope": "cross_doc", "target": "a"}
    with pytest.raises(ConfigError, match="does not compile"):
        cite.compile_patterns([dict(row, confidence=0.9)])


def test_target_vars() -> None:
    assert cite.target_vars("{a}/{b?x}") == [("a", False), ("b", True)]

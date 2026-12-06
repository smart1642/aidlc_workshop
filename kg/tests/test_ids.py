"""kg/ids.py (KG-01): the example IDs of 08-graph.md 2.1 · 3 to the letter."""

from __future__ import annotations

import hashlib

import pytest

from kg import ids as kid
from rqa_common.errors import InvalidError

pytestmark = pytest.mark.py39


def test_node_ids_reproduce_the_examples() -> None:
    assert kid.regulation_id("MFDS-GMP-REG") == "Regulation:MFDS-GMP-REG"
    assert kid.version_id_node("21CFR211", "2026-03-01") == "RegulationVersion:21CFR211@2026-03-01"
    assert (
        kid.clause_node_id("FDA/21CFR211/211.100(a)@2026-03-01")
        == "Clause:FDA/21CFR211/211.100(a)@2026-03-01"
    )
    assert kid.version_id_node("MFDS-GMP-REG", "2024-08-01.r2") == (
        "RegulationVersion:MFDS-GMP-REG@2024-08-01.r2"
    )
    assert kid.clause_node_id("MFDS/MFDS-GMP-REG/부칙/제1조@2024-08-01") == (
        "Clause:MFDS/MFDS-GMP-REG/부칙/제1조@2024-08-01"
    )


def test_edge_id_is_the_sha256_rule() -> None:
    src = "Clause:FDA/21CFR211/211.100(a)@2026-03-01"
    dst = "Clause:FDA/21CFR211/211.100(a)@2025-01-01"
    material = ("SUPERSEDES|" + src + "|" + dst + "|clauses").encode("utf-8")
    expected = "E:" + hashlib.sha256(material).hexdigest()[:32]
    assert kid.edge_id("SUPERSEDES", src, dst, "clauses") == expected
    assert len(expected) == 34
    # the source is part of the hash: another source is another edge
    assert kid.edge_id("SUPERSEDES", src, dst, "llm") != expected


def test_edge_id_normalizes_to_nfc() -> None:
    nfd = "Clause:MFDS/MFDS-GMP-REG/제1조@2024-08-01".replace("제", "제")
    nfc = "Clause:MFDS/MFDS-GMP-REG/제1조@2024-08-01"
    assert kid.edge_id("HAS_CLAUSE", "a", nfd, "clauses") == kid.edge_id(
        "HAS_CLAUSE", "a", nfc, "clauses"
    )


@pytest.mark.parametrize(
    "call",
    [
        lambda: kid.regulation_id("bad id"),
        lambda: kid.version_id_node("DOC", "2026-02-30"),
        lambda: kid.clause_node_id("FDA/21CFR211/211.100(a)"),
        lambda: kid.edge_id("SUPERSEDES", "a", "b", "made_up"),
        lambda: kid.edge_id("SUPERSEDES", "a|x", "b", "clauses"),
        lambda: kid.edge_id("SUPERSEDES", "", "b", "clauses"),
    ],
)
def test_bad_inputs_raise(call: object) -> None:
    with pytest.raises(InvalidError):
        call()  # type: ignore[operator]


def test_constants_cover_the_first_phase() -> None:
    assert kid.NODE_LABELS == ("Regulation", "RegulationVersion", "Clause")
    assert kid.EDGE_LABELS == ("HAS_VERSION", "HAS_CLAUSE", "SUPERSEDES")
    assert set(kid.EDGE_RULES) == set(kid.EDGE_LABELS)
    for how, source, evidence in kid.EDGE_RULES.values():
        assert how in kid.HOW_VALUES
        assert source in kid.SOURCE_VALUES
        assert evidence


def test_pair_rules_stay_inside_the_closed_lists() -> None:
    """Q08 Map B pair edges (08-graph.md 4.3): values from the closed how / source lists."""
    assert set(kid.PAIR_RULES) == {"similarity", "llm"}
    for how, source, evidence in kid.PAIR_RULES.values():
        assert how in kid.HOW_VALUES
        assert source in kid.SOURCE_VALUES
        assert evidence
    assert kid.POSITIONAL_LOW_CONFIDENCE < kid.RULE_CONFIDENCE

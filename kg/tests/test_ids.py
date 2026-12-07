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
    assert set(kid.EDGE_LABELS) <= set(kid.EDGE_RULES)  # Q10 adds ISSUED_BY / REPLACES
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


# --- Q10: timeless nodes (08-graph.md 2.1 · 3) ---------------------------------------------------


def test_timeless_node_ids() -> None:
    assert kid.agency_id("MFDS") == "Agency:MFDS"
    assert kid.agency_id("OTH-AU") == "Agency:OTH-AU"
    assert kid.topic_id("contamination_control") == "Topic:contamination_control"


@pytest.mark.parametrize("code", ["mfds", "", "MFDS ", "AGENCY-X1"])
def test_agency_code_follows_the_source_grammar(code: str) -> None:
    with pytest.raises(InvalidError):
        kid.agency_id(code)


@pytest.mark.parametrize("slug", ["Contamination", "1st", "a", "x" * 41, "with-dash", ""])
def test_topic_slug_grammar(slug: str) -> None:
    with pytest.raises(InvalidError):
        kid.topic_id(slug)


def test_external_ref_id_is_the_hash_of_the_normalized_citation() -> None:
    expected = hashlib.sha256(b"21 cfr part 820").hexdigest()[:16]
    assert kid.external_ref_id("  21 CFR   Part 820. ") == "ExternalRef:" + expected
    # NFKC: full-width digits and spaces fold to the same node
    wide = "\uff12\uff11\u3000\uff23\uff26\uff32 Part 820"
    assert kid.external_ref_id(wide) == "ExternalRef:" + expected


def test_relative_citation_gets_the_source_document_in_front() -> None:
    a = kid.external_ref_id("제5조", "KGT-A")
    b = kid.external_ref_id("제5조", "KGT-B")
    assert a != b
    material = "KGT-A|제5조".encode()
    assert a == "ExternalRef:" + hashlib.sha256(material).hexdigest()[:16]


@pytest.mark.parametrize("citation", ["", " .. ", "()"])
def test_empty_citation_is_refused(citation: str) -> None:
    with pytest.raises(InvalidError):
        kid.external_ref_id(citation)


def test_label_of() -> None:
    assert kid.label_of("Clause:FDA/21CFR211/211.100(a)@2026-03-01") == "Clause"
    assert kid.label_of("Agency:MFDS") == "Agency"
    with pytest.raises(InvalidError):
        kid.label_of("Article:1")
    with pytest.raises(InvalidError):
        kid.label_of("no-colon")


def test_label_lists() -> None:
    assert set(kid.ALL_NODE_LABELS) == {
        "Regulation",
        "RegulationVersion",
        "Clause",
        "Agency",
        "Topic",
        "ExternalRef",
    }
    assert len(kid.ALL_EDGE_LABELS) == 7  # SUPERSEDES covers clause and version pairs
    assert kid.EDGE_RULES[kid.ISSUED_BY] == ("rule", "registry", "sources.yaml:issuer")

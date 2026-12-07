"""Graph node / edge IDs and label constants (08-graph.md 2 · 3 · 4, KG-01, D-046).

The one place that makes graph IDs (the model never makes IDs) and holds the label, `how`,
`source` and `evidence` values. Python 3.9 syntax (Glue imports it). ID inputs are checked with
rqa_common.ids; the hash input is NFC then UTF-8, lower-case hex (08-graph.md 3).

[2nd phase] Q10 (KG-05 · KG-08 · KG-10 · KG-11) adds the Agency / Topic / ExternalRef labels,
ISSUED_BY / REPLACES / REFERENCES / ABOUT, agency_id / topic_id / external_ref_id, and a test ties
every function to the kg/kg_schema.yaml idRule through `tbox.id_for` (no rewrite).
"""

from __future__ import annotations

import hashlib
import re
import string
import unicodedata
from typing import Optional

from rqa_common import ids
from rqa_common.enums import DocStatus, WindowState
from rqa_common.errors import InvalidError

# --- labels (08-graph.md 2.1 · 2.2) ---------------------------------------------------------------
REGULATION = "Regulation"
REGULATION_VERSION = "RegulationVersion"
CLAUSE = "Clause"
HAS_VERSION = "HAS_VERSION"
HAS_CLAUSE = "HAS_CLAUSE"
SUPERSEDES = "SUPERSEDES"
# Q10 (08-graph.md 2.1 · 2.2): timeless nodes and the 2nd-phase edges.
AGENCY = "Agency"
TOPIC = "Topic"
EXTERNAL_REF = "ExternalRef"
ISSUED_BY = "ISSUED_BY"
REPLACES = "REPLACES"
REFERENCES = "REFERENCES"
ABOUT = "ABOUT"

# Document-scoped nodes (props.doc_id): reconcile and closing touch these labels only (D-044).
NODE_LABELS = (REGULATION, REGULATION_VERSION, CLAUSE)
# Timeless nodes shared by documents (no props.doc_id): upserted, never closed by one document.
SHARED_NODE_LABELS = (AGENCY, TOPIC, EXTERNAL_REF)
ALL_NODE_LABELS = (*NODE_LABELS, *SHARED_NODE_LABELS)
# The 1st-phase edges; Q10 adds the rest. Every edge carries props.doc_id of its source document,
# so the abox-load builder reconciles and closes all of them per document.
EDGE_LABELS = (HAS_VERSION, HAS_CLAUSE, SUPERSEDES)
ALL_EDGE_LABELS = (*EDGE_LABELS, ISSUED_BY, REPLACES, REFERENCES, ABOUT)

# --- closed value lists (08-graph.md 4.1 · 4.3) ---------------------------------------------------
HOW_RULE = "rule"
HOW_LLM = "llm"
HOW_VALUES = ("rule", "llm", "human")
SOURCE_REGISTRY = "registry"
SOURCE_CLAUSES = "clauses"
SOURCE_LLM = "llm"
SOURCE_CITE_PATTERNS = "cite_patterns"
SOURCE_VALUES = ("registry", "clauses", "cite_patterns", "llm", "human")
EVIDENCE_REGISTRY_VER = "registry:VER"
EVIDENCE_CLAUSES_JSON = "clauses.json"
EVIDENCE_SAME_CLAUSE_KEY = "rule:same_clause_key"
RULE_CONFIDENCE = 0.95
# Q08 (08-graph.md 4.3 · 4.4, D-048 · D-127): a Map B pair (number changed) and the lowered
# confidence of a positional same-key pair whose texts are not alike.
EVIDENCE_SIMILARITY = "rule:similarity"
EVIDENCE_CHANGE_LLM = "clause_change:llm"
POSITIONAL_LOW_CONFIDENCE = 0.6
# Q10 U1 (08-graph.md 4.3): version order, sources.yaml replaces, sources.yaml issuer.
EVIDENCE_VERSION_ORDER = "rule:version_order"
EVIDENCE_REPLACES = "sources.yaml:replaces"
EVIDENCE_ISSUER = "sources.yaml:issuer"
# Q10 U2 / U3: `cite_patterns:{id}` · `judgement:{run_id}` · `carry:{earlier clause_ver_id}`.
EVIDENCE_CITE_PREFIX = "cite_patterns:"
EVIDENCE_JUDGEMENT_PREFIX = "judgement:"
EVIDENCE_CARRY_PREFIX = "carry:"
ABOUT_CORRECT_CONFIDENCE = 0.8
ABOUT_UNSURE_CONFIDENCE = 0.5
L3_AUTO_VERIFIED = "auto_verified"
L3_VALUES = ("auto_verified", "human_verified", "human_rejected")
VERDICT_VALUES = ("CORRECT", "WRONG", "UNSURE")

# Node doc_status / window_state values the minimum check accepts (D-046). `invalid` is a
# meta.clause value only; graph rows that disappear are closed with in_source = false.
DOC_STATUS_VALUES = (DocStatus.FINAL.value, DocStatus.DRAFT.value)
WINDOW_STATE_VALUES = (
    WindowState.CLOSED.value,
    WindowState.OPEN.value,
    WindowState.OPEN_NO_START.value,
    WindowState.DRAFT.value,
    WindowState.CONFLICT.value,  # Q10 U1 (KG-12)
    WindowState.SAME_DATE_REVIEW.value,  # Q10 U1 (KG-12)
)

# label -> (how, source, evidence) of each 1st-phase edge rule (08-graph.md 4.3).
EDGE_RULES = {
    HAS_VERSION: (HOW_RULE, SOURCE_REGISTRY, EVIDENCE_REGISTRY_VER),
    HAS_CLAUSE: (HOW_RULE, SOURCE_CLAUSES, EVIDENCE_CLAUSES_JSON),
    SUPERSEDES: (HOW_RULE, SOURCE_CLAUSES, EVIDENCE_SAME_CLAUSE_KEY),
    ISSUED_BY: (HOW_RULE, SOURCE_REGISTRY, EVIDENCE_ISSUER),
    REPLACES: (HOW_RULE, SOURCE_REGISTRY, EVIDENCE_REPLACES),
}
# The version -> version SUPERSEDES (Q10 U1, 08-graph.md 4.3).
VERSION_SUPERSEDES_RULE = (HOW_RULE, SOURCE_REGISTRY, EVIDENCE_VERSION_ORDER)
# Map B pair method -> (how, source, evidence) of its clause SUPERSEDES (08-graph.md 4.3, Q08).
PAIR_RULES = {
    "similarity": (HOW_RULE, SOURCE_CLAUSES, EVIDENCE_SIMILARITY),
    "llm": (HOW_LLM, SOURCE_LLM, EVIDENCE_CHANGE_LLM),
}


def regulation_id(doc_id: str) -> str:
    """`Regulation:{doc_id}`."""
    return REGULATION + ":" + ids.check("doc_id", doc_id)


def version_id_node(doc_id: str, version_id: str) -> str:
    """`RegulationVersion:{doc_id}@{version_id}`."""
    ids.check("doc_id", doc_id)
    return REGULATION_VERSION + ":" + doc_id + "@" + ids.check_version_id(version_id)


def clause_node_id(clause_ver_id: str) -> str:
    """`Clause:{clause_ver_id}` = `Clause:{clause_key}@{version_id}`."""
    ids.split_clause_ver_id(clause_ver_id)
    return CLAUSE + ":" + clause_ver_id


def edge_id(label: str, src: str, dst: str, source: str) -> str:
    """`E:` + first 32 hex of sha256(label|src|dst|source), NFC then UTF-8 (immutable columns)."""
    if source not in SOURCE_VALUES:
        raise InvalidError("edge source outside the closed list: " + repr(source))
    for part in (label, src, dst):
        if not isinstance(part, str) or not part or "|" in part:
            raise InvalidError("edge id parts are non-empty strings without '|'")
    material = unicodedata.normalize("NFC", label + "|" + src + "|" + dst + "|" + source)
    return "E:" + hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]


# --- Q10: timeless nodes (08-graph.md 2.1 · 3) ---------------------------------------------------

TOPIC_SLUG_RE = re.compile(r"^[a-z][a-z0-9_]{1,39}$")
_EDGE_PUNCT = string.punctuation + "\u3000\u00b7\u2026\u300c\u300d\u201c\u201d\u2018\u2019"


def agency_id(code: str) -> str:
    """`Agency:{code}`; code = the document's `issuer` (D-030), the `source` grammar."""
    return AGENCY + ":" + ids.check("source", code)


def topic_id(slug: str) -> str:
    """`Topic:{slug}`; slug = the topics.yaml `id`."""
    if not isinstance(slug, str) or not TOPIC_SLUG_RE.match(slug):
        raise InvalidError("topic slug must match " + TOPIC_SLUG_RE.pattern + ": " + repr(slug))
    return TOPIC + ":" + slug


def normalize_citation(citation: str, src_doc_id: Optional[str] = None) -> str:
    """NFKC -> lower case -> runs of whitespace to one space -> whitespace and punctuation off both
    ends; a relative (same_doc) citation gets `{src_doc_id}|` in front (08-graph.md 3)."""
    if not isinstance(citation, str):
        raise InvalidError("citation must be a string")
    text = " ".join(unicodedata.normalize("NFKC", citation).lower().split())
    text = text.strip(_EDGE_PUNCT + " ")
    if not text:
        raise InvalidError("empty citation")
    if src_doc_id is not None:
        text = ids.check("doc_id", src_doc_id) + "|" + text
    return text


def external_ref_hash(citation: str, src_doc_id: Optional[str] = None) -> str:
    """First 16 hex of sha256 over the normalized citation (UTF-8)."""
    material = normalize_citation(citation, src_doc_id).encode("utf-8")
    return hashlib.sha256(material).hexdigest()[:16]


def external_ref_id(citation: str, src_doc_id: Optional[str] = None) -> str:
    """`ExternalRef:{sha256(normalized citation)[:16]}`."""
    return EXTERNAL_REF + ":" + external_ref_hash(citation, src_doc_id)


def label_of(node_id: str) -> str:
    """The label part of a node ID (`Clause:…` -> `Clause`)."""
    label = node_id.split(":", 1)[0] if ":" in node_id else ""
    if label not in ALL_NODE_LABELS:
        raise InvalidError("not a graph node id: " + repr(node_id))
    return label

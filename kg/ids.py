"""Graph node / edge IDs and label constants (08-graph.md 2 · 3 · 4, KG-01, D-046).

The one place that makes graph IDs (the model never makes IDs) and holds the label, `how`,
`source` and `evidence` values. Python 3.9 syntax (Glue imports it). ID inputs are checked with
rqa_common.ids; the hash input is NFC then UTF-8, lower-case hex (08-graph.md 3).

[2nd phase] Q10 adds agency_id / topic_id / external_ref_id and ties every function to the
kg_schema.yaml idRule with a test (no rewrite).
"""

from __future__ import annotations

import hashlib
import unicodedata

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

# What the 1st-phase builder makes (08-graph.md 0); closing touches these labels only.
NODE_LABELS = (REGULATION, REGULATION_VERSION, CLAUSE)
EDGE_LABELS = (HAS_VERSION, HAS_CLAUSE, SUPERSEDES)

# --- closed value lists (08-graph.md 4.1 · 4.3) ---------------------------------------------------
HOW_RULE = "rule"
HOW_LLM = "llm"
HOW_VALUES = ("rule", "llm", "human")
SOURCE_REGISTRY = "registry"
SOURCE_CLAUSES = "clauses"
SOURCE_LLM = "llm"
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

# Node doc_status / window_state values the minimum check accepts (D-046). `invalid` is a
# meta.clause value only; graph rows that disappear are closed with in_source = false.
DOC_STATUS_VALUES = (DocStatus.FINAL.value, DocStatus.DRAFT.value)
WINDOW_STATE_VALUES = (
    WindowState.CLOSED.value,
    WindowState.OPEN.value,
    WindowState.OPEN_NO_START.value,
    WindowState.DRAFT.value,
)

# label -> (how, source, evidence) of each 1st-phase edge rule (08-graph.md 4.3).
EDGE_RULES = {
    HAS_VERSION: (HOW_RULE, SOURCE_REGISTRY, EVIDENCE_REGISTRY_VER),
    HAS_CLAUSE: (HOW_RULE, SOURCE_CLAUSES, EVIDENCE_CLAUSES_JSON),
    SUPERSEDES: (HOW_RULE, SOURCE_CLAUSES, EVIDENCE_SAME_CLAUSE_KEY),
}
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

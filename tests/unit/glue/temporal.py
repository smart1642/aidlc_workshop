"""Helpers for the time fixtures tests/fixtures/kg_temporal/ (Python 3.9 syntax)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from glue.model import DocFacts, Plan, VersionDoc, plan_document
from rqa_common import ids, s3keys
from tests.unit.helpers import REPO_ROOT

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "kg_temporal"
NAMES = sorted(p.stem for p in FIXTURES.glob("*.json"))
PARSER = "parse-0.2.0+kordoc-4.25.45+rules-1a2b3c4d"
STABILITY = {
    "law_kr": "stable",
    "law_cfr": "stable",
    "numbered": "positional",
    "whole": "positional",
}


def load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / (name + ".json")).read_text(encoding="utf-8"))
    return data


def sha(seed: str) -> str:
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()


def doc_facts(fx: dict[str, Any]) -> DocFacts:
    d = fx["doc"]
    return DocFacts(
        source=d["source"],
        doc_id=d["doc_id"],
        title=d["title"],
        doc_type=d["doc_type"],
        lang=d.get("lang"),
        issuer=d.get("issuer"),
        source_keys=("PUB-" + d["source"] + "-001",),
    )


def clauses_file(fx: dict[str, Any], name: str) -> dict[str, Any]:
    d, v = fx["doc"], fx["versions"][name]
    file_sha = sha(d["doc_id"] + name)
    pv = v.get("parser", PARSER)
    clauses = []
    for c in v["clauses"]:
        key = ids.make_clause_key(d["source"], d["doc_id"], c["loc"].split("/"))
        seg = c["loc"] + ("(" + c["title"] + ")" if c.get("title") else "")
        tables = c.get("tables") or []
        item: dict[str, Any] = {
            "clause_key": key,
            "clause_ver_id": ids.make_clause_ver_id(key, v["version_id"]),
            "source": d["source"],
            "doc_id": d["doc_id"],
            "version_id": v["version_id"],
            "version_basis": v["version_basis"],
            "section_path": [d["title"], seg],
            "text": c["text"],
            "text_sha": ids.text_sha(c["text"], tables=tables),
            "file_sha": file_sha,
            "parser_version": pv,
            "number": c["loc"].split("/")[-1],
            "lang": d.get("lang"),
        }
        for opt in ("effective_override", "is_deleted"):
            if c.get(opt):
                item[opt] = c[opt]
        if tables:
            item["tables"] = tables
        clauses.append(item)
    return {
        "schema_version": "1.0",
        "source": d["source"],
        "doc_id": d["doc_id"],
        "version_id": v["version_id"],
        "file_sha": file_sha,
        "parser_version": pv,
        "method": fx["method"],
        "clauses": clauses,
    }


def version_doc(fx: dict[str, Any], name: str) -> VersionDoc:
    d, v = fx["doc"], fx["versions"][name]
    cf = clauses_file(fx, name)
    return VersionDoc(
        registry_sk="VER#" + v["version_id"] + "#" + sha("c" + d["doc_id"] + v["version_id"]),
        version_id=v["version_id"],
        version_basis=v["version_basis"],
        doc_status=v.get("doc_status", "final"),
        file_sha=cf["file_sha"],
        parsed_prefix=s3keys.parsed_prefix(
            d["source"], d["doc_id"], cf["file_sha"], cf["parser_version"]
        ),
        parser_version=cf["parser_version"],
        method=fx["method"],
        clauses=cf["clauses"],
        version_label=v.get("version_label"),
        published_at=v.get("published_at"),
        effective_at=v.get("effective_at"),
        repealed_date=v.get("repealed_date"),
        trust="web_official",
        source_url="https://example.org/" + d["doc_id"].lower(),
    )


def plan_for(name: str, run: int = -1) -> Plan:
    fx = load(name)
    return plan_document(doc_facts(fx), [version_doc(fx, n) for n in fx["runs"][run]])

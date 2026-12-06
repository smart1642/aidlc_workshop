"""Web API response schemas (contracts/api/*.schema.json, 05-contracts.md 9.2 · 10.2, D-171):
each schema is valid, has its example in contracts/examples/api/, and the real responses of the
test fixtures pass it. Paths of 9.2 and the schema list stay in step."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import test_web_collect_rows as COL
import test_web_date_rules as DR
import test_web_documents as DOC
import test_web_eval as EV
import test_web_reviews as REV
import test_web_revisions as RVS
from jsonschema import Draft202012Validator
from web_helpers import REPO_ROOT, Env, RecordingSql

from rqa_web.services.date_rules import rule_hash

API = REPO_ROOT / "contracts" / "api"
EXAMPLES = REPO_ROOT / "contracts" / "examples" / "api"


def _reviews() -> Any:
    return Env(sql=RecordingSql(REV.answer)).client(groups=("reviewer",))


def _docs() -> Any:
    return Env(sql=RecordingSql(DOC.answer)).client()


def _evals() -> Any:
    return Env(sql=RecordingSql(EV.answer)).client()


CALLS: dict[str, Callable[[], Any]] = {
    "collect_results": lambda: Env(registry=COL._registry()).client().get("/api/collect/results"),
    "documents": lambda: _docs().get("/api/documents"),
    "clause_at": lambda: _docs().get(
        "/api/clauses", params={"key": DOC.KEY, "as_of": "2025-01-01"}
    ),
    "clause_diff": lambda: _docs().get(
        "/api/clauses/diff", params={"key": DOC.KEY, "from": "2021-03-01", "to": "2024-08-01"}
    ),
    "reviews": lambda: _reviews().get("/api/reviews", params={"state": "all"}),
    "review_decision": lambda: _reviews().post(
        "/api/reviews/" + str(REV.ITEM["id"]) + "/decision", json={"decision": "reject"}
    ),
    "eval_runs": lambda: _evals().get("/api/eval/runs"),
    "eval_run": lambda: _evals().get("/api/eval/runs/" + EV.A),
    "eval_compare": lambda: _evals().get("/api/eval/compare", params={"a": EV.A, "b": EV.B}),
    "revisions": lambda: Env(registry=RVS._registry()).client().get("/api/revisions"),
    "admin_models": lambda: Env().client(groups=("admin",)).get("/api/admin/models"),
    "admin_date_rules": lambda: (
        Env(registry=COL._registry())
        .client(groups=("reviewer",))
        .get("/api/admin/sources/date-rules")
    ),
    "admin_date_rules_decision": lambda: (
        Env(registry=COL._registry(), sql=RecordingSql())
        .client(groups=("reviewer",))
        .post(
            "/api/admin/sources/MFDS/date-rules/decision",
            json={"rule_hash": rule_hash(DR.RULES["MFDS"]), "decision": "approve"},
        )
    ),
    "admin_sources": lambda: (
        Env(registry=COL._registry()).client(groups=("admin",)).get("/api/admin/sources")
    ),
}


def schema_names() -> list[str]:
    return sorted(p.name[: -len(".schema.json")] for p in API.glob("*.schema.json"))


def response(name: str) -> Any:
    r = CALLS[name]()
    assert r.status_code == 200, (name, r.text)
    return r.json()


def test_every_schema_has_a_call() -> None:
    assert set(schema_names()) == set(CALLS)


@pytest.mark.parametrize("name", schema_names())
def test_schema_example_and_response(name: str) -> None:
    schema = json.loads((API / (name + ".schema.json")).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert schema["$id"] == "contracts/api/" + name + ".schema.json"
    validator = Draft202012Validator(schema)
    example: Path = EXAMPLES / (name + ".json")
    assert example.is_file(), "no example for " + name
    validator.validate(json.loads(example.read_text(encoding="utf-8")))
    validator.validate(response(name))


def test_schema_rejects_a_missing_required_field() -> None:
    schema = json.loads((API / "reviews.schema.json").read_text(encoding="utf-8"))
    body = response("reviews")
    del body["items"][0]["kind"]
    assert list(Draft202012Validator(schema).iter_errors(body))

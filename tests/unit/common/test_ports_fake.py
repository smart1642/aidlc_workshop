"""Port contract tests run against the fakes, and the runtime profile loader (D-027)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from rqa_common import ports
from rqa_common.adapters.fake import (
    FakeLLM,
    FakeObjectStore,
    FakeRegistry,
    FakeRerank,
    FakeSql,
    FakeVectorSearch,
    fake_runtime,
)
from rqa_common.errors import ConfigError, InvalidError, NotFoundError, UnavailableError

pytestmark = pytest.mark.py39


# --- port contract suites (a real adapter must pass the same checks) ---------------------------


def object_store_contract(store: ports.ObjectStore) -> None:
    assert isinstance(store, ports.ObjectStore)
    store.put("raw/a/1.pdf", b"one", content_type="application/pdf")
    store.put("raw/a/2.pdf", b"two")
    store.put("parsed/x.json", b"{}")
    assert store.get("raw/a/1.pdf") == b"one"
    assert list(store.list("raw/a/")) == ["raw/a/1.pdf", "raw/a/2.pdf"]
    assert store.exists("raw/a/2.pdf")
    store.delete("raw/a/2.pdf")
    store.delete("raw/a/2.pdf")  # idempotent
    assert not store.exists("raw/a/2.pdf")
    with pytest.raises(NotFoundError):
        store.get("raw/a/2.pdf")


def registry_contract(reg: Any) -> None:
    assert isinstance(reg, ports.Registry)
    reg.transact(
        [
            {"Put": {"Item": {"PK": "DOC#A", "SK": "META", "status": "ACTIVE"}}},
            {"Put": {"Item": {"PK": "DOC#A", "SK": "VER#2026-03-01", "n": 1}}},
            {"Put": {"Item": {"PK": "DOC#B", "SK": "META"}}},
        ]
    )
    assert reg.get("DOC#A", "META") == {"PK": "DOC#A", "SK": "META", "status": "ACTIVE"}
    assert reg.get("DOC#A", "NONE") is None
    assert [r["SK"] for r in reg.query("DOC#A")] == ["META", "VER#2026-03-01"]
    assert [r["SK"] for r in reg.query("DOC#A", "VER#")] == ["VER#2026-03-01"]
    reg.transact([{"Delete": {"Key": {"PK": "DOC#B", "SK": "META"}}}])
    assert reg.get("DOC#B", "META") is None


def sql_contract(sql: Any) -> None:
    assert isinstance(sql, ports.Sql)
    assert sql.query("SELECT 1 AS x") == [{"x": 1}]
    assert sql.execute("UPDATE meta.clause SET a = 1") == 3
    assert sql.batch("INSERT INTO t VALUES (:a)", [{"a": 1}, {"a": 2}]) == 2


def test_fake_object_store_passes_contract() -> None:
    store = FakeObjectStore()
    object_store_contract(store)
    assert store.content_type("raw/a/1.pdf") == "application/pdf"
    for bad in ("", "/abs"):
        with pytest.raises(InvalidError):
            store.get(bad)
    with pytest.raises(InvalidError):
        store.put("k", "text")  # type: ignore[arg-type]


def test_fake_registry_passes_contract() -> None:
    reg = FakeRegistry()
    registry_contract(reg)
    item = {"PK": "P", "SK": "S", "v": [1]}
    reg.put(item)
    item["v"].append(2)
    assert reg.get("P", "S") == {"PK": "P", "SK": "S", "v": [1]}  # stored a copy


def test_fake_registry_rejects() -> None:
    reg = FakeRegistry()
    with pytest.raises(InvalidError):
        reg.query("P", index="GSI1")
    with pytest.raises(InvalidError):
        reg.put({"PK": "P"})
    reg.put({"PK": "P", "SK": "S"})
    with pytest.raises(InvalidError):
        reg.transact([{"Delete": {"Key": {"PK": "P", "SK": "S"}}}, {"Update": {}}])
    assert reg.get("P", "S") is not None  # nothing applied when one op fails
    with pytest.raises(InvalidError):
        reg.transact([{"ConditionCheck": {}}])


def test_fake_registry_update_set_and_remove() -> None:
    reg = FakeRegistry()
    reg.put({"PK": "P", "SK": "S", "a": 1, "gone": True})
    reg.transact(
        [
            {
                "Update": {
                    "Key": {"PK": "P", "SK": "S"},
                    "UpdateExpression": "SET a = :a, #s = :s REMOVE gone",
                    "ExpressionAttributeNames": {"#s": "status"},
                    "ExpressionAttributeValues": {":a": 2, ":s": "LOADED"},
                }
            },
            {
                "Update": {
                    "Key": {"PK": "P", "SK": "NEW"},
                    "UpdateExpression": "SET b = :b",
                    "ExpressionAttributeValues": {":b": [1]},
                }
            },
        ]
    )
    assert reg.get("P", "S") == {"PK": "P", "SK": "S", "a": 2, "status": "LOADED"}
    assert reg.get("P", "NEW") == {"PK": "P", "SK": "NEW", "b": [1]}


@pytest.mark.parametrize(
    "body",
    [
        {"UpdateExpression": "SET a = :missing"},
        {"UpdateExpression": "ADD n :one", "ExpressionAttributeValues": {":one": 1}},
        {"UpdateExpression": ""},
        {"UpdateExpression": "SET a = :a", "ConditionExpression": "attribute_exists(PK)"},
        {"UpdateExpression": "SET PK = :p", "ExpressionAttributeValues": {":p": "Q"}},
    ],
)
def test_fake_registry_update_rejects(body: dict[str, Any]) -> None:
    reg = FakeRegistry()
    reg.put({"PK": "P", "SK": "S"})
    with pytest.raises(InvalidError):
        reg.transact([{"Update": {"Key": {"PK": "P", "SK": "S"}, **body}}])
    assert reg.get("P", "S") == {"PK": "P", "SK": "S"}


def test_fake_sql_passes_contract_and_rejects_unscripted() -> None:
    sql = FakeSql().on_query(r"^SELECT 1", [{"x": 1}]).on_execute(r"UPDATE meta\.clause", 3)
    sql_contract(sql)
    assert [c.method for c in sql.calls] == ["query", "execute", "batch"]
    with pytest.raises(UnavailableError):
        sql.query("SELECT 2")
    with pytest.raises(UnavailableError):
        sql.execute("DELETE FROM t")
    with pytest.raises(InvalidError):
        sql.batch("x", [], chunk=0)


def test_fake_llm_queues_per_node_and_default() -> None:
    llm = FakeLLM().script("route", {"route": "lookup"}).script("default", {"text": "d"})
    assert isinstance(llm, ports.LLM)
    assert llm.structured("route", [], {"type": "object"}) == {"route": "lookup"}
    assert llm.converse("compose", [{"role": "user", "content": "q"}]) == {"text": "d"}
    assert [c.args["node"] for c in llm.calls] == ["route", "compose"]
    with pytest.raises(UnavailableError):
        llm.converse("route", [])


def test_fake_vector_search_and_rerank() -> None:
    hits = [{"clause_ver_id": "a", "score": 0.2}, {"clause_ver_id": "b", "score": 0.9}]
    vs = FakeVectorSearch().script(None, hits).script("특정", hits[:1])
    assert isinstance(vs, ports.VectorSearch)
    assert vs.retrieve("아무거나", filters={}, k=1) == hits[:1]
    assert vs.retrieve("특정", filters={"source": "MFDS"}) == hits[:1]
    assert FakeVectorSearch().retrieve("q", filters={}) == []
    with pytest.raises(InvalidError):
        vs.retrieve("q", filters={}, k=0)
    rr = FakeRerank()
    assert isinstance(rr, ports.Rerank)
    assert [c["clause_ver_id"] for c in rr.top("q", hits, 1)] == ["b"]
    with pytest.raises(InvalidError):
        rr.top("q", hits, 0)


# --- runtime profiles -------------------------------------------------------------------------


def test_runtime_fake_profile_builds_fresh_fakes() -> None:
    rt = ports.runtime("fake")
    assert isinstance(rt.object_store, FakeObjectStore)
    assert isinstance(rt.sql, FakeSql)
    assert ports.runtime("fake").object_store is not rt.object_store
    assert isinstance(fake_runtime().llm, FakeLLM)


def test_runtime_default_profile_comes_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RQA_RUNTIME_PROFILE", "fake")
    assert isinstance(ports.runtime().registry, FakeRegistry)


def _profile(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, body: str) -> None:
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / ("runtime." + name + ".yaml")).write_text(body, encoding="utf-8")
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(tmp_path))


def test_runtime_yaml_profile_uses_registered_adapters(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ports.register_adapter("object_store", "memtest", FakeObjectStore)
    _profile(tmp_path, monkeypatch, "unit", "ports:\n  object_store: memtest\n  rerank: null\n")
    rt = ports.runtime("unit")
    assert isinstance(rt.object_store, FakeObjectStore)
    assert rt.llm is None
    assert rt.rerank is None
    assert "memtest" in ports.registered_adapters()["object_store"]


@pytest.mark.parametrize(
    "body",
    ["ports:\n  llm: not-registered\n", "ports:\n  teleport: x\n", "nothing: 1\n", "- a\n"],
)
def test_runtime_yaml_profile_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str
) -> None:
    _profile(tmp_path, monkeypatch, "bad", body)
    with pytest.raises(ConfigError):
        ports.runtime("bad")


def test_runtime_profile_name_and_file_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(tmp_path))
    with pytest.raises(ConfigError):
        ports.runtime("missing")
    with pytest.raises(ConfigError):
        ports.runtime("../etc")
    with pytest.raises(ConfigError):
        ports.register_adapter("teleport", "x", FakeObjectStore)

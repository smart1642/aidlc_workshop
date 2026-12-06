"""glue/gates.py: the shrink rule, the KB count gate and the graph shrink guard (07 17.1, D-076)."""

from __future__ import annotations

import json

import pytest

from glue import gates as G
from rqa_common import s3keys
from rqa_common.adapters.fake import FakeObjectStore, FakeRegistry
from tests.unit.glue.memsql import MemSql

pytestmark = pytest.mark.py39

RULE = G.ShrinkRule(0.1, 5)


def test_shrink_rule_uses_the_larger_of_ratio_and_floor() -> None:
    assert RULE.limit(20) == 5.0  # 10% of 20 = 2 < 5 rows
    assert RULE.limit(200) == 20.0
    # small source: a drop of 5 passes, 6 holds
    assert G.shrunk({"MFDS": 20}, {"MFDS": 15}, RULE) == []
    assert G.shrunk({"MFDS": 20}, {"MFDS": 14}, RULE) == [
        {"key": "MFDS", "previous": 20, "current": 14, "limit": 5}
    ]
    # large source: exactly 10% passes, one more row holds
    assert G.shrunk({"FDA": 200}, {"FDA": 180}, RULE) == []
    assert [r["key"] for r in G.shrunk({"FDA": 200}, {"FDA": 179}, RULE)] == ["FDA"]


def test_shrink_rule_edges() -> None:
    # a source that disappeared counts as 0; a zero or missing previous count is skipped
    assert G.shrunk({"EMA": 50}, {}, RULE)[0]["current"] == 0
    assert G.shrunk({"EMA": 0}, {}, RULE) == []
    assert G.shrunk({}, {"NEW": 10}, RULE) == []
    # growth never holds
    assert G.shrunk({"FDA": 10}, {"FDA": 500}, RULE) == []


def test_kb_gate_holds_and_carries_the_baseline_forward() -> None:
    gate = G.kb_gate(G.empty_gate(), {"MFDS": 10}, {"MFDS": 30}, RULE)
    assert gate["held"] is True
    assert gate["reasons"] == ["kb_count"]
    assert gate["kb"]["baseline_next"] == {"MFDS": 30}  # the next run still compares with 30
    nxt = G.kb_gate(G.empty_gate(), {"MFDS": 10}, gate["kb"]["baseline_next"], RULE)
    assert nxt["held"] is True
    ok = G.kb_gate(G.empty_gate(), {"MFDS": 29}, {"MFDS": 30}, RULE)
    assert ok["held"] is False
    assert ok["kb"]["baseline_next"] == {"MFDS": 29}


def test_allow_shrink_releases_the_gate_and_resets_the_baseline() -> None:
    gate = G.kb_gate(G.empty_gate("v2 invalidated by hand"), {"MFDS": 10}, {"MFDS": 30}, RULE)
    assert gate["held"] is False
    assert gate["released"] == ["kb_count"]
    assert gate["allow_shrink"] == "v2 invalidated by hand"
    assert gate["kb"]["shrunk"][0]["key"] == "MFDS"
    assert gate["kb"]["baseline_next"] == {"MFDS": 10}


def test_first_run_has_no_baseline() -> None:
    gate = G.kb_gate(G.empty_gate(), {"MFDS": 3}, None, RULE)
    assert gate["held"] is False
    assert gate["kb"]["baseline"] is None
    assert G.kb_baseline(None) is None
    assert G.kb_baseline({"gate": {"kb": None}}) is None
    assert G.kb_baseline({"gate": {"kb": {"baseline_next": {"A": "4"}}}}) == {"A": 4}


def test_kb_counts_reads_live_rows_per_source() -> None:
    sql = MemSql()
    sql.kb_counts = [{"source": "FDA", "n": 7}, {"source": "MFDS", "n": "3"}]
    assert G.kb_counts(sql) == {"FDA": 7, "MFDS": 3}


def test_previous_summary_from_latest_ingest() -> None:
    store, registry = FakeObjectStore(), FakeRegistry()
    assert G.previous_summary(store, registry, "ingest-2026-12-11") is None  # first run
    registry.put({"PK": "RUN", "SK": "LATEST_INGEST", "run_id": "ingest-2026-12-10"})
    assert G.previous_summary(store, registry, "ingest-2026-12-10") is None  # same run
    assert G.previous_summary(store, registry, "ingest-2026-12-11") is None  # no file
    key = s3keys.staging_prefix("load", "ingest-2026-12-10") + "summary.json"
    store.put(key, json.dumps({"gate": {"kb": {"baseline_next": {"X": 1}}}}).encode("utf-8"))
    prev = G.previous_summary(store, registry, "ingest-2026-12-11")
    assert G.kb_baseline(prev) == {"X": 1}
    store.put(key, b"[]")
    assert G.previous_summary(store, registry, "ingest-2026-12-11") is None


def test_graph_gate_on_presence_counts() -> None:
    prev = {"run_id": "ingest-2026-12-10", "nodes": {"Clause": 40}, "edges": {"SUPERSEDES": 9}}
    cur = {"run_id": "ingest-2026-12-11", "nodes": {"Clause": 30}, "edges": {"SUPERSEDES": 9}}
    assert G.presence_counts(prev) == {"node:Clause": 40, "edge:SUPERSEDES": 9}
    gate = G.empty_gate()
    assert G.graph_gate(gate, prev, cur, RULE) is False  # held: keep the stored presence
    assert gate["reasons"] == ["graph_shrink"]
    assert gate["graph"]["shrunk"][0]["key"] == "node:Clause"
    gate = G.empty_gate()
    assert G.graph_gate(gate, None, cur, RULE) is True  # no stored presence: first load
    released = G.empty_gate("ok")
    assert G.graph_gate(released, prev, cur, RULE) is True


def test_stored_presence() -> None:
    store = FakeObjectStore()
    assert G.stored_presence(store) is None
    store.put(s3keys.PRESENCE_KEY, b'{"nodes": {}}')
    assert G.stored_presence(store) == {"nodes": {}}
    store.put(s3keys.PRESENCE_KEY, b"[1]")
    assert G.stored_presence(store) is None

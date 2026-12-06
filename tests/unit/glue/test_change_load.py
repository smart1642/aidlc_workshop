"""glue/change_load.py: Map B files, pair links and the version verdict (07 16, D-127 · D-128)."""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from glue import change_load as CH
from rqa_common import s3keys
from rqa_common.adapters.fake import FakeObjectStore
from rqa_common.errors import InvalidError
from tests.unit.glue.temporal import plan_for

pytestmark = pytest.mark.py39

RUN = "ingest-2026-12-10"
K = "MFDS/KGT-SHIFT/"
V1, V2 = "2024-05-01", "2026-05-01"


def row(key: str, change_type: str, **kw: Any) -> dict[str, Any]:
    out: dict[str, Any] = {
        "clause_key": K + key,
        "from_ver": "" if change_type == "added" else V1,
        "to_ver": "" if change_type == "deleted" else V2,
        "change_type": change_type,
        "match_method": None,
        "match_score": None,
        "change_class": "substantive",
        "summary": "가짜 요약",
        "evidence_from": None,
        "evidence_to": None,
        "model": "fake-model",
        "prompt_version": "classify@1",
        "confidence": 0.9,
        "from_key": None if change_type == "added" else K + key,
    }
    out.update(kw)
    return out


def shifted_doc() -> dict[str, Any]:
    """The change file Map B writes for tests/fixtures/kg_temporal/shifted.json."""
    rows = [
        row("1.1", "added"),
        row("1.2", "renumbered", match_method="similarity", match_score=1.0,
            change_class="editorial", from_key=K + "1.1", summary=None, model=None,
            prompt_version=None, confidence=1.0),
        row("1.3", "modified", match_method="similarity", match_score=0.7273, from_key=K + "1.2"),
        row("1.4", "renumbered", match_method="similarity", match_score=1.0,
            change_class="editorial", from_key=K + "1.3", confidence=1.0),
        row("1.5", "modified", match_method="llm", match_score=0.8, from_key=K + "1.4"),
        row("1.6", "renumbered", match_method="similarity", match_score=1.0,
            change_class="editorial", from_key=K + "1.5", confidence=1.0),
        row("2.1", "deleted", change_class=None, confidence=None),
    ]  # fmt: skip
    return {
        "schema_version": "1.0",
        "run_id": RUN,
        "doc_id": "KGT-SHIFT",
        "source": "MFDS",
        "pairs": [{"from_ver": V1, "to_ver": V2, "rows": rows}],
    }


def test_parse_counts_and_verdict() -> None:
    doc = CH.parse_doc(shifted_doc(), RUN)
    (pair,) = doc.pairs
    assert len(pair.rows) == 7
    assert pair.counts() == {"substantive": 4, "editorial": 3, "unclassified": 1}
    assert pair.verdict() == "REVISED"
    editorial = CH.Pair(V1, V2, [r for r in pair.rows if r["change_class"] == "editorial"])
    assert (editorial.verdict(), editorial.counts()) == (
        "EDITORIAL",
        {"substantive": 0, "editorial": 3},
    )
    assert CH.Pair(V1, V2).verdict() == "UNCHANGED"


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        (lambda d: d.update(schema_version="2.0"), "schema_version"),
        (lambda d: d.update(run_id="ingest-2026-12-11"), "another run"),
        (lambda d: d.update(doc_id=""), "doc_id"),
        (lambda d: d["pairs"].append(dict(d["pairs"][0])), "once"),
        (lambda d: d["pairs"][0].update(to_ver=""), "once"),
        (lambda d: d["pairs"][0]["rows"][0].update(change_type="moved"), "change_type"),
        (lambda d: d["pairs"][0]["rows"][1].update(match_method="guess"), "match_method"),
        (lambda d: d["pairs"][0]["rows"][0].update(change_class="minor"), "change_class"),
        (lambda d: d["pairs"][0]["rows"][0].update(clause_key=""), "clause_key"),
        (lambda d: d["pairs"][0]["rows"][0].update(from_ver=V1), "versions"),
        (lambda d: d["pairs"][0]["rows"][0].update(from_key=K + "x"), "from_key"),
        (lambda d: d["pairs"][0]["rows"][6].update(match_method="number"), "no match"),
        (lambda d: d["pairs"][0]["rows"][2].update(match_method=None), "needs match_method"),
        (lambda d: d["pairs"][0]["rows"][2].update(confidence=1.5), "confidence"),
        (lambda d: d["pairs"][0]["rows"][2].update(match_score=True), "match_score"),
        (lambda d: d["pairs"][0]["rows"][2].update(summary=3), "summary"),
        (lambda d: d["pairs"][0]["rows"].append(dict(d["pairs"][0]["rows"][2])), "repeat"),
    ],
)
def test_broken_files_are_refused(edit: Any, message: str) -> None:
    data = copy.deepcopy(shifted_doc())
    edit(data)
    with pytest.raises(InvalidError, match=message):
        CH.parse_doc(data, RUN)
    with pytest.raises(InvalidError):
        CH.parse_doc([], RUN)


def test_read_changes_and_links() -> None:
    store = FakeObjectStore()
    prefix = s3keys.staging_prefix("change", RUN)
    store.put(prefix + "KGT-SHIFT.json", json.dumps(shifted_doc()).encode("utf-8"))
    store.put(prefix + "notes.txt", b"ignored")
    raw = CH.read_changes(store, RUN)
    assert list(raw) == ["KGT-SHIFT"]
    plan = plan_for("shifted")
    staged = CH.parse_doc(raw["KGT-SHIFT"], RUN)
    links = CH.links(plan, staged, [])
    assert [(lk.to_key[-3:], lk.from_key[-3:], lk.method) for lk in links] == [
        ("1.2", "1.1", "similarity"),
        ("1.3", "1.2", "similarity"),
        ("1.4", "1.3", "similarity"),
        ("1.5", "1.4", "llm"),
        ("1.6", "1.5", "similarity"),
    ]
    assert CH.adjacent_pairs(plan) == [(V1, V2)]
    assert CH.stale_pairs(plan, staged) == []


def test_stored_rows_fill_pairs_this_run_did_not_compare() -> None:
    plan = plan_for("shifted")
    stored = [
        {"clause_key": K + "1.6", "from_key": K + "1.5", "from_ver": V1, "to_ver": V2,
         "match_method": "similarity"},
        {"clause_key": K + "1.6", "from_key": K + "1.5", "from_ver": "2023-01-01", "to_ver": V2,
         "match_method": "similarity"},
        {"clause_key": K + "1.3", "from_key": None, "from_ver": V1, "to_ver": V2,
         "match_method": "llm"},
    ]  # fmt: skip
    assert [lk.to_key for lk in CH.links(plan, None, stored)] == [K + "1.6"]
    staged = CH.parse_doc(dict(shifted_doc(), pairs=[{"from_ver": V1, "to_ver": V2}]), RUN)
    assert CH.links(plan, staged, stored) == []  # this run's (empty) pair wins


def test_verdicts_and_wanted_pairs() -> None:
    plan = plan_for("shifted")
    v1, v2 = plan.finals()
    staged = CH.parse_doc(shifted_doc(), RUN)
    items = {v2.registry_sk: {"status": "CHANGED"}}
    out = CH.verdicts(plan, staged, items)
    assert out == {
        v2.registry_sk: {
            "status": "REVISED",
            "revision_counts": {"substantive": 4, "editorial": 3, "unclassified": 1},
        }
    }
    assert CH.verdicts(plan, staged, {v2.registry_sk: {"status": "WITHDRAWN"}}) == {}
    assert CH.verdicts(plan, None, items) == {}
    stale = CH.parse_doc(dict(shifted_doc(), pairs=[{"from_ver": "2020-01-01", "to_ver": V2}]), RUN)
    assert CH.verdicts(plan, stale, items) == {}
    assert CH.stale_pairs(plan, stale) == [("2020-01-01", V2)]
    assert CH.stale_pairs(plan, None) == []
    assert CH.wanted_pairs(plan, [v2.registry_sk]) == [(V1, V2)]
    assert CH.wanted_pairs(plan, [v1.registry_sk]) == [(V1, V2)]
    assert CH.wanted_pairs(plan, []) == []


def test_change_params_and_empty_write() -> None:
    staged = CH.parse_doc(shifted_doc(), RUN)
    params = CH.change_params(staged.pairs[0].rows[0], "KGT-SHIFT", RUN)
    assert set(params) == set(CH.COLUMNS)
    assert (params["doc_id"], params["run_id"], params["from_ver"]) == ("KGT-SHIFT", RUN, "")
    assert CH.write_changes(object(), None, "KGT-SHIFT", RUN) == 0  # type: ignore[arg-type]

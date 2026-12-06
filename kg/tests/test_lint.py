"""`python -m kg.lint` (08-graph.md 7.5): passes on the repo, fails on each broken rule."""

from __future__ import annotations

import copy
import shutil
from pathlib import Path
from typing import Any, Callable

import pytest

from kg import cite, lint, tbox

pytestmark = pytest.mark.py39

KG = Path(__file__).resolve().parents[1]
GATES = {"kg.gate.references_precision": 0.9, "kg.gate.about_precision": 0.8}


@pytest.fixture(scope="module")
def base() -> tbox.TBox:
    return tbox.load()


def test_repo_tbox_passes(capsys: pytest.CaptureFixture[str]) -> None:
    assert lint.run(gates=GATES) == ([], [])
    assert lint.main([]) == 0
    assert "kg.lint: OK" in capsys.readouterr().out


def changed(t: tbox.TBox, edit: Callable[[tbox.TBox], None]) -> tbox.TBox:
    c = tbox.TBox(
        copy.deepcopy(t.kg_schema),
        copy.deepcopy(t.reg_vocab),
        copy.deepcopy(t.topics),
        copy.deepcopy(t.cite_patterns),
    )
    edit(c)
    return c


def _vocab(i: int, **kv: Any) -> Callable[[tbox.TBox], None]:
    return lambda t: t.reg_vocab[i].update(kv)


@pytest.mark.parametrize(
    ("edit", "needle"),
    [
        (_vocab(0, node="Agency:mfds"), "node Agency:mfds"),
        (_vocab(0, node="Regulation:MFDS"), "idRule form"),
        (_vocab(0, aliases=["FDA"]), "collides"),
        (_vocab(0, id="agency.fda"), "duplicate id"),
        (_vocab(0, id="doctype.mfds"), "does not start with"),
        (lambda t: t.reg_vocab[0].pop("node"), "needs node"),
        (lambda t: t.reg_vocab[-2].update(node="Agency:MFDS"), "needs value"),
    ],
)
def test_vocab_rules(base: tbox.TBox, edit: Callable[[tbox.TBox], None], needle: str) -> None:
    found = lint.vocab_problems(changed(base, edit))
    assert any(needle in p for p in found), found


def _set_broader(slug: str, up: Any) -> Callable[[tbox.TBox], None]:
    def edit(t: tbox.TBox) -> None:
        next(x for x in t.topics if x["id"] == slug)["broader"] = up

    return edit


@pytest.mark.parametrize(
    ("edit", "needle"),
    [
        (_set_broader("training", "nowhere"), "points nowhere"),
        (_set_broader("personnel", "training"), "cycle"),
        (_set_broader("production", "training"), "deeper than 2"),
        (lambda t: t.topics.append(dict(t.topics[0])), "duplicate id"),
    ],
)
def test_topic_rules(base: tbox.TBox, edit: Callable[[tbox.TBox], None], needle: str) -> None:
    errors, _ = lint.topic_problems(changed(base, edit))
    assert any(needle in p for p in errors), errors


def test_topic_count_is_a_warning(base: tbox.TBox) -> None:
    errors, warnings = lint.topic_problems(changed(base, lambda t: t.topics.__delitem__(slice(25))))
    assert errors == []
    assert warnings == ["topics: 4 items (20~30 expected)"]


@pytest.mark.parametrize(
    ("row", "needle"),
    [
        ({"pattern": "(?P<a", "target": "x"}, "does not compile"),
        ({"pattern": "(?P<a>x)", "target": "{b}"}, "not a named group: b"),
        ({"pattern": "(?P<a>x)", "target": "{self_doc_id}/{a}", "scope": "cross_doc"}, "same_doc"),
        ({"pattern": "(?P<a>x)", "target": "{self_source?x}/{a}"}, "cannot be optional"),
        ({"pattern": "(?P<a>x)", "target": "{law_doc_id}/{a}", "scope": "cross_doc"}, "law"),
        ({"pattern": "(?P<law>x)", "target": "{law_doc_id}", "scope": "same_doc"}, "cross_doc"),
    ],
)
def test_cite_rules(row: dict[str, Any], needle: str) -> None:
    full = {"id": "p", "source": "FDA", "scope": "same_doc", "confidence": 0.9, **row}
    found = cite.problems(full)
    assert any(needle in p for p in found), found


def test_cite_duplicate_id(base: tbox.TBox) -> None:
    c = changed(base, lambda t: t.cite_patterns.append(dict(t.cite_patterns[0])))
    assert any("duplicate id" in p for p in lint.cite_problems(c))


def _node(label: str, **kv: Any) -> Callable[[tbox.TBox], None]:
    return lambda t: t.kg_schema["nodes"][label].update(kv)


def _edge(label: str, **kv: Any) -> Callable[[tbox.TBox], None]:
    return lambda t: t.kg_schema["edges"][label].update(kv)


@pytest.mark.parametrize(
    ("edit", "needle"),
    [
        (_node("Clause", idRule="Clause:{clause_key}@{ver}"), "not in props: ver"),
        (_node("Agency", idRule="Agent:{code}"), "does not start with Agency:"),
        (_node("Clause", props={"clause_key": "enum(colour)", "version_id": "str"}), "colour"),
        (_node("Clause", props={"clause_key": "text", "version_id": "str"}), "unknown TBox"),
        (_edge("ABOUT", to=["Subject"]), "label unknown: Subject"),
        (_edge("ABOUT", how=["magic"]), "how outside enums"),
        (_edge("ABOUT", confidence={"min": 0.9, "max": 0.5}), "min > max"),
        (_edge("ABOUT", asOf="later"), "asOf outside"),
        (_edge("ABOUT", gate={"metric": "precision", "threshold": 0.7, "n": 20}), "differs"),
        (_edge("ABOUT", gate=None), "needs a gate"),
        (lambda t: t.kg_schema["nodes"].pop("Topic"), "node labels differ"),
        (lambda t: t.kg_schema["edges"].pop("ABOUT"), "edge names differ"),
        (lambda t: t.kg_schema["enums"]["how"].append("guess"), "enums.how"),
    ],
)
def test_schema_rules(base: tbox.TBox, edit: Callable[[tbox.TBox], None], needle: str) -> None:
    found = lint.schema_problems(changed(base, edit), GATES)
    assert any(needle in p for p in found), found


def test_main_fails_on_a_broken_folder(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for name in tbox.FILES.values():
        shutil.copy(KG / name, tmp_path / name)
    shutil.copytree(KG / "schema", tmp_path / "schema")
    text = (KG / "cite_patterns.yaml").read_text(encoding="utf-8")
    (tmp_path / "cite_patterns.yaml").write_text(
        text.replace('target: "FDA/21CFR{part}', 'target: "FDA/21CFR{prt}'), encoding="utf-8"
    )
    assert lint.main(["--path", str(tmp_path)]) == 1
    assert "not a named group: prt" in capsys.readouterr().out
    (tmp_path / "topics.yaml").write_text("- {}\n", encoding="utf-8")
    errors, _ = lint.run(str(tmp_path), GATES)
    assert any("fails its schema" in e for e in errors)

"""kg/tbox.py: load · map · label card · routes · terms · idRule (08-graph.md 7 · 8.1)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from kg import ids as kid
from kg import tbox
from rqa_common.errors import ConfigError, InvalidError

pytestmark = pytest.mark.py39

KG = Path(__file__).resolve().parents[1]
PRESENCE: dict[str, Any] = {
    "schema_version": "1.0",
    "generated_at": "2026-12-04T09:00:00Z",
    "run_id": "ingest-2026-12-04",
    "nodes": {
        "Regulation": 2,
        "RegulationVersion": 3,
        "Clause": 10,
        "Agency": 2,
        "Topic": 4,
        "ExternalRef": 0,
    },
    "edges": {
        "HAS_VERSION": 3,
        "HAS_CLAUSE": 10,
        "SUPERSEDES": 4,
        "ISSUED_BY": 2,
        "REPLACES": 0,
        "REFERENCES": 3,
        "ABOUT": 5,
    },
    "edges_draft": {"ABOUT": 2},
    "edges_by_source": {"REFERENCES": {"FDA": 3, "MFDS": 0}, "ISSUED_BY": {"FDA": 1, "MFDS": 1}},
    "degree_max": {"SUPERSEDES": {"out": 1, "in": 1}, "REFERENCES": {"out": 3, "in": 250}},
    "props": {"Clause": ["clause_key", "number", "title"], "Agency": ["code", "name"]},
}


@pytest.fixture(scope="module")
def t() -> tbox.TBox:
    return tbox.load(presence=PRESENCE)


def enabled(base: tbox.TBox, *labels: str) -> tbox.TBox:
    """A copy with some labels / edges switched on (as a person would after H-45)."""
    schema = json.loads(json.dumps(base.kg_schema))
    for label in labels:
        group = "edges" if label.isupper() else "nodes"
        schema[group][label]["enabled"] = True
    return tbox.TBox(schema, base.reg_vocab, base.topics, base.cite_patterns, base.presence)


def test_load_reads_the_four_files(t: tbox.TBox) -> None:
    assert set(t.nodes) == set(kid.ALL_NODE_LABELS)
    assert set(t.edges) == set(kid.ALL_EDGE_LABELS)
    assert t.defaults["revisionMaxDepth"] == 20
    assert 20 <= len(t.topics) <= 30
    assert t.enums["window_state"] == list(kid.WINDOW_STATE_VALUES)


def test_files_also_pass_jsonschema() -> None:
    jsonschema = pytest.importorskip("jsonschema")  # not in the Python 3.9 venv
    import yaml

    for key, name in tbox.FILES.items():
        data = yaml.safe_load((KG / name).read_text(encoding="utf-8"))
        schema = json.loads((KG / "schema" / (key + ".schema.json")).read_text("utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.validate(data, schema)


def copy_kg(tmp_path: Path) -> Path:
    for name in tbox.FILES.values():
        shutil.copy(KG / name, tmp_path / name)
    shutil.copytree(KG / "schema", tmp_path / "schema")
    return tmp_path


def test_broken_files_fail_the_load(tmp_path: Path) -> None:
    base = copy_kg(tmp_path)
    assert tbox.load(base).presence is None
    (base / "topics.yaml").write_text("- id: [unclosed\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid YAML"):
        tbox.load(base)
    (base / "topics.yaml").write_text("- id: Bad\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="fails its schema"):
        tbox.load(base)
    (base / "topics.yaml").unlink()
    with pytest.raises(ConfigError, match="cannot read"):
        tbox.load(base)


def test_unknown_key_in_kg_schema_is_an_error(tmp_path: Path) -> None:
    base = copy_kg(tmp_path)
    text = (KG / "kg_schema.yaml").read_text(encoding="utf-8")
    (base / "kg_schema.yaml").write_text(text + "extra: 1\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="extra"):
        tbox.load(base)


def test_bad_presence_is_refused() -> None:
    with pytest.raises(ConfigError, match="presence"):
        tbox.load(presence=dict(PRESENCE, run_id="collect-2026-12-04"))


def test_map_shows_only_enabled_labels_with_rows(t: tbox.TBox) -> None:
    text = t.summary()
    assert "presence ingest-2026-12-04" in text
    assert "- Clause (조항 하나의 한 판) props: clause_key, number, title" in text
    assert "ISSUED_BY" in text
    assert "SUPERSEDES" in text
    assert "REPLACES" not in text  # 0 rows
    assert "REFERENCES" not in text
    assert "ABOUT" not in text
    assert "Topic" not in text
    assert "ExternalRef" not in text
    assert "RegulationVersion (규정의 한 판)\n" in text  # no real props known -> no list


def test_partial_sources_note_after_enabling(t: tbox.TBox) -> None:
    on = enabled(t, "REFERENCES", "ExternalRef")
    text = on.summary()
    assert "-REFERENCES-> Clause: " in text  # ExternalRef has 0 rows -> not shown
    assert "(일부 기관 조항에만: FDA)" in text
    assert on.partial_sources("ISSUED_BY") is None


def test_map_without_presence_says_not_confirmed() -> None:
    assert tbox.NOT_CONFIRMED in tbox.load().summary()


def test_label_card(t: tbox.TBox) -> None:
    card = t.label_card("Clause")
    assert card["count"] == 10
    assert card["props"] == ["clause_key", "number", "title"]
    assert {e["edge"] for e in card["edges_out"]} == {"SUPERSEDES"}
    assert {e["edge"] for e in card["edges_in"]} == {"HAS_CLAUSE", "SUPERSEDES"}
    assert card["time"] == "valid_from <= as_of < valid_to"
    assert t.label_card("Agency")["time"] == "timeless"
    with pytest.raises(InvalidError):
        t.label_card("Article")


def test_routes_go_through_transit_labels_only(t: tbox.TBox) -> None:
    routes = t.routes("Clause", "Clause")
    assert [("SUPERSEDES", "out", "Clause")] in routes
    assert [("SUPERSEDES", "in", "Clause")] in routes
    # Regulation and RegulationVersion are not transit: no Agency -> Clause route
    assert t.routes("Agency", "Clause") == []
    assert t.routes("Regulation", "RegulationVersion") == [
        [("HAS_VERSION", "out", "RegulationVersion")]
    ]
    with pytest.raises(InvalidError):
        t.routes("Clause", "Article")


def test_routes_skip_a_middle_label_over_the_degree_cap(t: tbox.TBox) -> None:
    on = enabled(t, "ABOUT", "Topic", "REFERENCES")
    routes = on.routes("Topic", "RegulationVersion")
    assert [("ABOUT", "in", "Clause"), ("HAS_CLAUSE", "in", "RegulationVersion")] in routes
    # REFERENCES in-degree 250 > transitMaxDegree 200: no route leaves Clause by REFERENCES/in
    assert not any(("REFERENCES", "in", "Clause") in p[1:] for p in on.routes("Topic", "Clause"))
    assert all(len(p) <= on.defaults["hopLimit"] for p in on.routes("Topic", "Clause"))


def test_match_terms(t: tbox.TBox) -> None:
    hits = t.match_terms("식약처 고시와 미국 FDA guidance, 약사법 제5조")
    assert hits == [
        ("agency.mfds", "Agency:MFDS"),
        ("doctype.regulation", "regulation"),
        ("agency.fda", "Agency:FDA"),
        ("doctype.guidance", "guidance"),
        ("regulation.law_pharm_act", "Regulation:LAW-PHARM-ACT"),
    ]
    assert t.match_terms("FDAX and fda.") == [("agency.fda", "Agency:FDA")]  # word boundary
    assert t.match_terms("nothing here") == []


def test_id_for_equals_kg_ids(t: tbox.TBox) -> None:
    assert t.id_for("Agency", code="MFDS") == kid.agency_id("MFDS")
    assert t.id_for("Topic", slug="production") == kid.topic_id("production")
    assert t.id_for("ExternalRef", citation="제5조", src_doc_id="KGT-A") == kid.external_ref_id(
        "제5조", "KGT-A"
    )
    assert t.id_for("Regulation", doc_id="21CFR211") == kid.regulation_id("21CFR211")
    assert t.id_for(
        "RegulationVersion", doc_id="21CFR211", version_id="2026-03-01"
    ) == kid.version_id_node("21CFR211", "2026-03-01")
    with pytest.raises(InvalidError, match="needs version_id"):
        t.id_for("RegulationVersion", doc_id="21CFR211")
    with pytest.raises(InvalidError, match="hash or citation"):
        t.id_for("ExternalRef")


def test_every_first_phase_id_equals_the_id_rule(t: tbox.TBox) -> None:
    from glue import abox_load as A
    from tests.unit.glue.temporal import NAMES, STABILITY, plan_for

    for name in NAMES:
        rows = A.build_graph(plan_for(name), "ingest-2026-12-10", STABILITY)
        for n in rows.nodes:
            assert t.id_for(n["label"], **n["props"]) == n["id"], (name, n["id"])


def test_value_types(t: tbox.TBox) -> None:
    enums = t.enums
    assert tbox.value_ok("2026-01-01", "date?", enums)
    assert not tbox.value_ok("2026-1-1", "date", enums)
    assert tbox.value_ok(None, "int?", enums)
    assert not tbox.value_ok(None, "int", enums)
    assert not tbox.value_ok(True, "int", enums)
    assert tbox.value_ok(1.5, "num", enums)
    assert tbox.value_ok("open", "enum(window_state)", enums)
    assert not tbox.value_ok("ajar", "enum(window_state)", enums)
    assert tbox.value_ok([], "list", enums)
    assert tbox.value_ok(False, "bool", enums)
    with pytest.raises(ConfigError):
        tbox.parse_type("text")


def test_vocab_helpers(t: tbox.TBox) -> None:
    assert "LAW" not in t.agency_vocab()  # no Agency:LAW (D-030)
    assert t.agency_vocab()["MFDS"]["pref"]["ko"] == "식품의약품안전처"
    assert t.regulation_vocab()["약사법"] == "LAW-PHARM-ACT"
    assert t.topic("production")["broader"] is None
    with pytest.raises(InvalidError):
        t.topic("nope")

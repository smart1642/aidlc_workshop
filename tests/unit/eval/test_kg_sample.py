"""eval/kg_sample.py on fake edges (08-graph.md 13.2, GR-36): stratified seeded draw, the second
round, and the sequential rule for REFERENCES and ABOUT. The real judgement is a person's (H-45)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

from eval import kg_sample as KS
from rqa_common.config import thresholds

RUN = "ingest-2026-12-07"


def ref(i: int, pattern: str, source: str = "MFDS", resolved: bool = True) -> dict[str, Any]:
    dst = (
        "Clause:" + source + "/FAKE-B/제" + str(i) + "조@2024-01-01"
        if resolved
        else ("ExternalRef:" + str(i))
    )
    return {
        "id": "Edge:R" + str(i).zfill(3) + pattern,
        "label": "REFERENCES",
        "src": "Clause:" + source + "/FAKE-A/제" + str(i) + "조@2024-01-01",
        "dst": dst,
        "evidence": "cite:" + pattern,
        "props": {"doc_id": "FAKE-A", "cited_text": "제" + str(i) + "조"},
        "draft": False,
        "in_source": True,
        "valid_from": 20240101,
        "valid_to": 99991231,
    }


def about(i: int, topic: str, draft: bool = False) -> dict[str, Any]:
    return {
        "id": "Edge:A" + str(i).zfill(3) + topic,
        "label": "ABOUT",
        "src": "Clause:MFDS/FAKE-A/제" + str(i) + "조@2024-01-01",
        "dst": "Topic:" + topic,
        "evidence": "judgement:" + RUN,
        "props": {"doc_id": "FAKE-A"},
        "draft": draft,
        "in_source": True,
    }


EDGES = (
    [ref(i, "art_ko") for i in range(30)]
    + [ref(100 + i, "art_ko", "LAW", resolved=False) for i in range(5)]
    + [ref(200 + i, "law_name") for i in range(3)]
)


def test_draw_is_stratified_seeded_and_the_second_round_does_not_repeat() -> None:
    first = KS.draw(EDGES, "REFERENCES", RUN)
    assert len(first) == 20
    strata = [r["stratum"] for r in first[:3]]
    assert strata == ["art_ko|LAW", "art_ko|MFDS", "law_name|MFDS"]  # round-robin, sorted
    assert sum(1 for r in first if r["stratum"] == "law_name|MFDS") == 3  # small stratum all in
    assert KS.draw(list(reversed(EDGES)), "REFERENCES", RUN) == first  # same order, same rows
    assert KS.draw(EDGES, "REFERENCES", "ingest-2026-12-08") != first  # the seed is the run
    more = KS.draw(EDGES, "REFERENCES", RUN, more=True)
    assert len(more) == 10
    assert not {r["edge_id"] for r in more} & {r["edge_id"] for r in first}
    assert {r["resolved"] for r in first} == {"y", "n"}


def test_draw_skips_hidden_edges_and_other_labels() -> None:
    edges = [about(i, "quality_system") for i in range(3)] + [
        about(9, "training", draft=True),
        dict(about(8, "training"), in_source=False),
        ref(1, "art_ko"),
    ]
    rows = KS.draw(edges, "ABOUT", RUN)
    assert [r["stratum"] for r in rows] == ["quality_system"] * 3
    assert {r["resolved"] for r in rows} == {""}
    with pytest.raises(SystemExit):
        KS.ordered(edges, "ISSUED_BY", RUN)


@pytest.mark.parametrize(
    ("label", "marks", "decision"),
    [
        ("REFERENCES", [True] * 19 + [False], "enable"),
        ("REFERENCES", [True] * 15 + [False] * 5, "disable"),
        ("REFERENCES", [True] * 17 + [False] * 3, "more"),
        ("REFERENCES", [True] * 17 + [False] * 3 + [True] * 10, "enable"),  # 27 of 30
        ("REFERENCES", [True] * 17 + [False] * 3 + [True] * 9 + [False], "disable"),
        ("ABOUT", [True] * 18 + [False] * 2, "enable"),
        ("ABOUT", [True] * 13 + [False] * 7, "disable"),
        ("ABOUT", [True] * 14 + [False] * 6 + [True] * 10, "enable"),  # 24 of 30
        ("ABOUT", [True] * 16 + [False] * 4 + [True] * 7 + [False] * 3, "disable"),
    ],
)
def test_sequential_rule(label: str, marks: list[bool], decision: str) -> None:
    assert KS.decide(label, marks)["decision"] == decision


def test_rule_needs_20_or_30_rows() -> None:
    with pytest.raises(SystemExit, match="20 or 30"):
        KS.decide("ABOUT", [True] * 25)


def test_rules_match_the_threshold_start_values() -> None:
    KS.check_rules(thresholds())
    with pytest.raises(SystemExit, match="change both"):
        KS.check_rules({"kg.gate.references_precision": 0.85, "kg.gate.about_precision": 0.8})


def test_judged_rejects_blank_marks_mixed_labels_and_repeats() -> None:
    rows = [{"label": "ABOUT", "edge_id": "e1", "correct": "y"}]
    assert KS.judged(rows) == ("ABOUT", [True])
    with pytest.raises(SystemExit, match="y or n"):
        KS.judged([{"label": "ABOUT", "edge_id": "e1", "correct": ""}])
    with pytest.raises(SystemExit, match="one label"):
        KS.judged([*rows, {"label": "REFERENCES", "edge_id": "e2", "correct": "n"}])
    with pytest.raises(SystemExit, match="twice"):
        KS.judged(rows + rows)


def _judge(path: Path, good: int) -> None:
    rows = KS.read_csv(path.read_text(encoding="utf-8"))
    for i, r in enumerate(rows):
        r["correct"] = "y" if i < good else "n"
    path.write_bytes(KS.to_csv(rows))


def test_cli_draw_then_score_in_two_rounds(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    edges = tmp_path / "edges.jsonl"
    edges.write_text("\n".join(json.dumps(e) for e in EDGES) + "\n", encoding="utf-8")
    first, second = tmp_path / "s" / "r1.csv", tmp_path / "s" / "r2.csv"
    base = ["draw", "--edges", str(edges), "--label", "REFERENCES", "--run-id", RUN]
    assert KS.main([*base, "--out", str(first)], root=tmp_path) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["rows"] == 20
    assert out["s3_key"] == "kg/staging/samples/REFERENCES_" + RUN + ".csv"
    _judge(first, 17)
    KS.main(["score", "--csv", str(first)], root=tmp_path)
    assert json.loads(capsys.readouterr().out)["decision"] == "more"
    KS.main([*base, "--out", str(second), "--more"], root=tmp_path)
    capsys.readouterr()
    _judge(second, 10)
    KS.main(["score", "--csv", str(first), str(second)], root=tmp_path)
    result = json.loads(capsys.readouterr().out)
    assert (result["decision"], result["correct"], result["n"]) == ("enable", 27, 30)
    assert 0 < result["resolution_rate"] < 1


def test_cli_refuses_paths_outside_the_working_folder(tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    outside = tmp_path / "edges.jsonl"
    outside.write_text("", encoding="utf-8")
    with pytest.raises(SystemExit, match="leaves the working folder"):
        KS.main(
            ["draw", "--edges", str(outside), "--label", "ABOUT", "--run-id", RUN,
             "--out", str(work / "x.csv")],
            root=work,
        )  # fmt: skip

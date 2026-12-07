"""v0.1 -> repository golden format (agent-docs/design/12-eval.md 3.2 · 3.3 · 3.6, D-069)."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

from eval import convert_v01 as C
from eval import golden as G
from rqa_common.errors import ConfigError
from tests.unit.helpers import REPO_ROOT

SRC = REPO_ROOT / "inputs" / "golden" / "v0.1"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def work(tmp_path: Path) -> Path:
    """A working folder holding copies of the inputs the converter reads."""
    shutil.copytree(SRC, tmp_path / "inputs" / "golden" / "v0.1")
    (tmp_path / "config").mkdir()
    for name in ("targets_public.csv", "sources.yaml"):
        shutil.copy(REPO_ROOT / "config" / name, tmp_path / "config" / name)
    return tmp_path


def _run(work: Path, suffix: str = "") -> tuple[int, Path, Path]:
    qa = "out/qa" + suffix + ".jsonl"
    dates = "out/dates" + suffix + ".csv"
    code = C.main(["--qa-out", qa, "--dates-out", dates], root=work)
    return code, work / qa, work / dates


def test_converts_without_touching_inputs_and_is_byte_stable(work: Path) -> None:
    before = {p.name: _sha(p) for p in SRC.iterdir()}
    code, qa1, d1 = _run(work, "1")
    assert code == 0
    code, qa2, d2 = _run(work, "2")
    assert code == 0
    assert qa1.read_bytes() == qa2.read_bytes()
    assert d1.read_bytes() == d2.read_bytes()
    assert {p.name: _sha(p) for p in SRC.iterdir()} == before


def test_committed_files_equal_a_fresh_conversion(work: Path) -> None:
    _, qa, dates = _run(work)
    assert qa.read_bytes() == G.QA_GOLD.read_bytes()
    assert dates.read_bytes() == G.DATES_GOLD.read_bytes()


def test_committed_golden_files_pass_schema_and_limits() -> None:
    qa = G.load_qa(G.QA_GOLD, REPO_ROOT)
    assert len(qa.rows) >= 19
    for item in qa.rows:
        assert G.qa_format_problems(item) == [], item["qid"]
    assert G.duplicate_ids(qa.rows, "qid") == set()
    assert all(i["status"] in G.STATUSES for i in qa.rows)
    dates = G.load_dates(G.DATES_GOLD, REPO_ROOT)
    for row in dates.rows:
        assert G.dates_format_problems(row) == [], row["site_code"]
        assert row["annotator"] == "owner"


def test_qa_mapping_rules(work: Path) -> None:
    _, qa, _ = _run(work)
    items = {i["qid"]: i for i in G.parse_qa(qa.read_bytes())}
    assert len(items) == 19
    assert all(i["status"] == "draft" for i in items.values())
    assert all(g["clause_key"] is None for i in items.values() for g in i["gold"])
    assert all(i["expected_facts"] == [] and i["alt_gold"] == [] for i in items.values())
    assert (items["G01"]["type"], items["G01"]["subtype"]) == ("clause_search", "number")
    assert (items["G03"]["type"], items["G03"]["agency"]) == ("agency_compare", ["FDA", "EC"])
    assert items["G18"]["type"] == "no_answer"
    assert items["G18"]["gold"] == []
    assert (items["G19"]["type"], items["G19"]["subtype"]) == ("revision_history", "false_premise")
    assert items["G05"]["as_of"] == "2026-12-04"
    assert items["G01"]["as_of"] is None
    for qid in ("G05", "G19"):
        assert items[qid]["gold"][0]["doc"] is None
        assert items[qid]["note"].startswith(C.NOTE_DOC_NOT_IN_TARGETS)
    meta = sorted(q for q, i in items.items() if any(g["locator"] == "doc_meta" for g in i["gold"]))
    assert meta == ["G08", "G11", "G13", "G14", "G15", "G16", "G17"]
    assert [g["locator"] for g in items["G08"]["gold"]] == ["doc_meta", "clause"]
    assert items["G17"]["gold"][0]["doc"] == "LAW-PHARM-ACT"  # document row of PUB-LAW-028
    assert items["G01"]["gold"][0]["doc"] == "PUB-EC-002"  # temporary doc row = site code
    received = json.loads((SRC / C.QA_FILE).read_text("utf-8").splitlines()[0])
    assert items["G01"]["gold"][0]["quote"] == received["gold"][0]["quote"]
    assert items["G01"]["reference_answer"] == received["answer"]
    assert items["G03"]["split"] == "dev"  # demo stays dev
    assert items["G06"]["split"] == "test"  # third clause_search item


def test_dates_mapping_rules(work: Path) -> None:
    _, _, dates = _run(work)
    rows = {r["site_code"]: r for r in G.parse_dates(dates.read_bytes())}
    assert len(rows) == 19
    assert rows["PUB-FDA-036"]["skip_fields"] == "enacted_date;revised_date"
    assert rows["PUB-FDA-066"]["skip_fields"] == "enacted_date"
    for code in ("PUB-LAW-015", "PUB-MFDS-012"):
        assert rows[code]["skip_fields"] == "enacted_date;effective_date;revised_date"
    assert all(r["annotator"] == "owner" and r["snippet"] == "" for r in rows.values())
    assert all(r["expected_check_needed"] == "" for r in rows.values())
    assert rows["PUB-ICH-001"]["src_status"] == "SUPERSEDED"
    assert rows["PUB-ICH-001"]["kind"] == "regulation"
    assert rows["PUB-FDA-036"]["enacted_date"]  # YYYY-MM value kept, only skipped


def test_existing_output_stops(work: Path) -> None:
    out = work / "out"
    out.mkdir()
    (out / "qa.jsonl").write_text("edited by a person\n", encoding="utf-8")
    assert _run(work)[0] == 2
    assert (out / "qa.jsonl").read_text(encoding="utf-8") == "edited by a person\n"


def test_bad_inputs(work: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert C.main(["--src", "../elsewhere"], root=work) == 2
    assert "outside the working folder" in capsys.readouterr().err
    assert C.main(["--src", "missing"], root=work) == 2
    with pytest.raises(ConfigError):
        C.agency_of("EMA-001")
    with pytest.raises(ConfigError, match=r"unknown v0\.1 type"):
        C.convert_qa([{"qid": "G90", "type": "opinion"}], {}, {})

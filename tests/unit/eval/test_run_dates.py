"""eval/run_dates.py: date golden set against collect results (12-eval.md 4.3, EV-06)."""

from __future__ import annotations

import io
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

from eval import run_dates as RD
from eval.golden import load_dates
from rqa_common.adapters.fake import FakeObjectStore, FakeSql
from tests.unit.helpers import REPO_ROOT

FIX = REPO_ROOT / "tests" / "unit" / "fixtures"
RUN = "eval-dates-20260101T000000Z-abcdef1"
RAW = "raw/EMA/PUB-EMA-001/" + "a" * 64 + ".html"


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copy(FIX / "results.csv", tmp_path / "results.csv")
    shutil.copy(FIX / "dates_gold.csv", tmp_path / "gold.csv")
    monkeypatch.setenv("RQA_EVAL_OUT", str(tmp_path / "out"))
    monkeypatch.setenv("RQA_GIT_SHA", "abcdef1234")
    return tmp_path


def _results() -> list[dict[str, str]]:
    return RD.read_result_csv((FIX / "results.csv").read_bytes())


def test_csv_run_prints_row_table_and_saves(ws: Path) -> None:
    out = io.StringIO()
    argv = ["--csv", "results.csv", "--golden", "gold.csv", "--eval-run-id", RUN]
    assert RD.main(argv, root=ws, out=out) == 0
    text = out.getvalue()
    assert "PUB-EMA-001 | O | O | O | O | ." in text
    assert "PUB-FDA-001 | O | X | O | O | ." in text
    assert "PUB-ICH-001 | O | O | - | O | ." in text
    assert "PUB-WHO-999 | X | X | X | X | .  (no result row)" in text
    result = json.loads((ws / "out" / (RUN + ".json")).read_text(encoding="utf-8"))
    m = result["metrics"]
    assert m["date_acc"] == pytest.approx(7 / 11, abs=1e-4)  # 3 + 3 + 2 skipped-one + 3 misses
    assert m["effective_date_acc"] == 0.5
    assert m["revised_date_acc"] == pytest.approx(0.6667)
    assert m["row_exact"] == 0.5
    assert m["check_needed_acc"] == 0.75
    assert m["snippet_found"] is None  # --csv: no raw file read
    assert m["n_missing"] == 1
    assert result["run"]["kind"] == "dates"
    assert [i["passed"] for i in result["items"]] == [True, False, True, False]


def test_formula_guard_is_removed_when_reading_csv() -> None:
    ich = next(r for r in _results() if r["site_code"] == "PUB-ICH-001")
    assert ich["date_snippet"].startswith("=Step 4")
    assert ich["version_name"] == "@rev 1"


def test_snippet_check_against_raw_text() -> None:
    gold = load_dates(FIX / "dates_gold.csv", REPO_ROOT).rows
    found = {RAW: "<p>Date for coming into effect: 1 August 2024</p>"}
    rows, m = RD.evaluate(gold, _results(), found.get)
    by = {r["site_code"]: r for r in rows}
    assert by["PUB-EMA-001"]["snippet_found"] is True
    assert by["PUB-FDA-001"]["snippet_found"] is None  # no snippet, no raw_key
    assert by["PUB-WHO-999"]["snippet_found"] is False  # no result row
    assert m["snippet_found"] == 0.5
    rows, _ = RD.evaluate(gold, _results(), {RAW: "another text"}.get)
    assert rows[0]["snippet_found"] is False


def test_empty_golden_matches_only_empty_result() -> None:
    gold = {"site_code": "S", "enacted_date": "", "effective_date": "", "revised_date": ""}
    same = RD.compare_row(gold, {"enacted_date": None, "check_needed": ""}, None)
    assert same["row_exact"] is True
    assert same["check_needed_match"] is True
    other = RD.compare_row(gold, {"enacted_date": "2020-01-01", "check_needed": "x"}, None)
    assert other["fields"]["enacted_date"] == "mismatch"
    assert other["check_needed_match"] is False


def test_run_id_mode_with_registry_rows_and_save_all(ws: Path) -> None:
    store = FakeObjectStore()
    store.put(RAW, b"Date for coming into effect: 1 August 2024")
    sql = FakeSql().on_execute("INSERT INTO app.eval_run", 1)
    rows: list[dict[str, Any]] = json.loads(
        (REPO_ROOT / "tests" / "fixtures" / "collect_result" / "rows.json").read_text()
    )
    asked: list[str] = []

    def fetch(run_id: str) -> Any:
        asked.append(run_id)
        return rows, RD.s3_reader(store), sql, store

    argv = ["--run-id", "run-1", "--golden", "gold.csv", "--save", "all", "--eval-run-id", RUN]
    argv += ["--ref-list", "ref.csv", "--out", "copy.json"]
    out = io.StringIO()
    assert RD.main(argv, root=ws, out=out, fetch=fetch) == 0
    assert asked == ["run-1"]
    assert "PUB-EMA-001 | O | O | O | O | O" in out.getvalue()
    saved = json.loads(store.get("eval/runs/" + RUN + "/result.json"))
    assert saved["run"]["summary"]["results"] == "run:run-1"
    assert saved["run"]["summary"]["ref_list"].startswith("given")
    assert saved == json.loads((ws / "copy.json").read_text(encoding="utf-8"))
    assert sql.calls[0].args["params"]["kind"] == "dates"
    assert sql.calls[1].args["n"] == 4
    assert RD.s3_reader(store)("raw/none") is None


def test_bad_inputs_exit_2(ws: Path) -> None:
    base = ["--golden", "gold.csv", "--eval-run-id", RUN]
    assert RD.main(["--csv", "/etc/passwd", *base], root=ws, out=io.StringIO()) == 2
    (ws / "bad.csv").write_text("site_code,url\nX,y\n", encoding="utf-8")
    assert RD.main(["--csv", "bad.csv", *base], root=ws, out=io.StringIO()) == 2
    run_id = ["--eval-run-id", "eval-qa-20260101T000000Z-abcdef1"]
    argv = ["--csv", "results.csv", "--golden", "gold.csv", *run_id]
    assert RD.main(argv, root=ws, out=io.StringIO()) == 2
    text = (ws / "gold.csv").read_text(encoding="utf-8")
    (ws / "gold.csv").write_text(text.replace("2024-08-01", "2024-13-01"), encoding="utf-8")
    assert RD.main(["--csv", "results.csv", *base], root=ws, out=io.StringIO()) == 2


def test_duplicate_eval_run_is_refused(ws: Path) -> None:
    argv = ["--csv", "results.csv", "--golden", "gold.csv", "--eval-run-id", RUN]
    assert RD.main(argv, root=ws, out=io.StringIO()) == 0
    assert RD.main(argv, root=ws, out=io.StringIO()) == 2

"""Wilson interval and exact McNemar (12-eval.md 9.1, D-103): hand-computed values."""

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

from eval import runinfo, stats
from rqa_common.errors import ConfigError, InvalidError

RUN_A = "eval-qa-20260101T000000Z-abcdef1"
RUN_B = "eval-qa-20260101T000001Z-abcdef1"


def test_wilson_matches_hand_computation() -> None:
    # 18 of 20: centre 0.83555, half 0.13659 -> (0.6990, 0.9721); GR-36 quotes "about 0.70"
    assert stats.wilson(18, 20, 1.96) == (0.699, 0.9721)
    # 0 of 10: the lower end stays at 0, upper 2 x 0.19208 / 1.38416 = 0.2775
    assert stats.wilson(0, 10, 1.96) == (0.0, 0.2775)
    assert stats.wilson(10, 10, 1.96) == (0.7225, 1.0)


def test_wilson_edges() -> None:
    assert stats.wilson(0, 0, 1.96) is None
    with pytest.raises(InvalidError):
        stats.wilson(3, 2, 1.96)
    with pytest.raises(InvalidError):
        stats.wilson(-1, 2, 1.96)


def test_mcnemar_exact_values() -> None:
    # b=1, c=6: 2 x (C(7,0) + C(7,1)) / 2^7 = 2 x 8 / 128
    assert stats.mcnemar_exact(1, 6) == 0.125
    assert stats.mcnemar_exact(6, 1) == 0.125
    assert stats.mcnemar_exact(0, 6) == 0.03125
    assert stats.mcnemar_exact(0, 0) == 1.0
    assert stats.mcnemar_exact(3, 3) == 1.0  # capped at 1
    with pytest.raises(InvalidError):
        stats.mcnemar_exact(-1, 2)


def _values(pattern: str) -> dict[str, bool]:
    return {f"G{i:02d}": ch == "1" for i, ch in enumerate(pattern, start=1)}


def test_paired_few_discordant_is_never_significant() -> None:
    a = _values("1111000000")
    b = _values("0000000000")  # 4 discordant, all one way: p 0.125 anyway, but rule first
    result = stats.paired(a, b, "r5_strict", min_discordant=4, alpha=0.05)
    assert (result.a_only, result.b_only, result.discordant) == (4, 0, 4)
    assert result.verdict == "not_significant_few_discordant"
    assert not result.significant


def test_paired_significant_and_not() -> None:
    a = _values("0000000000")
    b = _values("1111110000")
    result = stats.paired(a, b, "r5_strict", min_discordant=4, alpha=0.05)
    assert (result.both, result.neither, result.b_only) == (0, 4, 6)
    assert result.p_value == 0.03125
    assert result.verdict == "b_better"
    assert result.significant
    a2 = _values("1000000000")
    b2 = _values("0111111000")
    mixed = stats.paired(a2, b2, "r5_strict", min_discordant=4, alpha=0.05)
    assert mixed.discordant == 7
    assert mixed.p_value == 0.125
    assert mixed.verdict == "not_significant"
    # only shared items count
    shared = stats.paired({"G01": True, "G02": False}, {"G01": False}, "k", min_discordant=0,
                          alpha=0.05)  # fmt: skip
    assert shared.n_pairs == 1
    assert shared.a_only == 1


def _result(run_id: str, values: dict[str, bool | None], sha: str = "abc") -> dict[str, Any]:
    items = [{"q_id": q, "scores": {"r5_strict": v}, "passed": bool(v)} for q, v in values.items()]
    return {"run": {"run_id": run_id, "summary": {"golden_sha": sha}}, "items": items}


def test_compare_runs_and_errors() -> None:
    a = _result(RUN_A, {**_values("0000000000"), "G11": None})
    b = _result(RUN_B, _values("1111110000"))
    out = stats.compare(a, b, "r5_strict")
    assert out["n_pairs"] == 10
    assert out["verdict"] == "b_better"
    assert out["golden_sha"] == "abc"
    assert stats.compare(a, b, "passed")["b_only"] == 6
    with pytest.raises(ConfigError):
        stats.compare(a, _result(RUN_B, _values("1"), sha="other"), "r5_strict")
    with pytest.raises(ConfigError):
        stats.compare(_result(RUN_A, {"G01": None}), b, "r5_strict")
    bad = {"run": a["run"], "items": [{"q_id": "G01", "scores": {"r5_strict": 0.5}}]}
    with pytest.raises(InvalidError):
        stats.compare(bad, b, "r5_strict")


@pytest.fixture
def out_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(runinfo, "out_dir", lambda: tmp_path / "out")
    yield tmp_path / "out"
    shutil.rmtree(tmp_path / "out", ignore_errors=True)


def test_cli_compares_stored_runs(out_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runinfo.write_json(out_dir / (RUN_A + ".json"), _result(RUN_A, _values("0000000000")))
    runinfo.write_json(out_dir / (RUN_B + ".json"), _result(RUN_B, _values("1111110000")))
    monkeypatch.setattr(stats.G, "inside", lambda p, root=None: out_dir.parent / p)
    buf = io.StringIO()
    code = stats.main([RUN_A, RUN_B, "--out", "cmp.json"], out=buf)
    assert code == 0
    assert "b_better" in buf.getvalue()
    assert json.loads((out_dir.parent / "cmp.json").read_text())["discordant"] == 6


def test_cli_errors(out_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert stats.main(["not-a-run", RUN_B]) == 2
    assert stats.main([RUN_A, RUN_B]) == 2  # nothing stored
    assert "no stored run" in capsys.readouterr().err

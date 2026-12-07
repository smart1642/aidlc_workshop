"""eval/sample_s1.py (06-collect-dates.md 4.2, D-033): fake 80-row input + the real reproduction."""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pytest

from eval import sample_s1 as s
from tests.unit.helpers import REPO_ROOT

COLUMNS = [
    "site_code",
    "url",
    "source",
    "stratum",
    "category",
    "title",
    "kind",
    "doc_type",
    "fetch",
    "dup_of",
    "note",
]


BASELINE_ROWS = 247  # S1 sample is drawn from the first 247 rows; rows 248~ were appended by D-113


def baseline_targets(tmp_path: Path) -> Path:
    """config/targets_public.csv cut to the 247 rows the S1 sample was drawn from (D-113)."""
    raw = (REPO_ROOT / "config/targets_public.csv").read_bytes()
    lines = raw.splitlines(keepends=True)
    out = tmp_path / "targets_247.csv"
    out.write_bytes(b"".join(lines[: BASELINE_ROWS + 1]))
    return out


def _row(code: str, source: str, stratum: str, dup_of: str = "", category: str = "해외") -> dict:
    return {
        "site_code": code,
        "url": "https://example.org/" + code.lower(),
        "source": source,
        "stratum": stratum,
        "category": category,
        "title": "Title, " + code,
        "kind": "regulation",
        "doc_type": "guidance",
        "fetch": "http",
        "dup_of": dup_of,
        "note": "",
    }


def fake_rows() -> list[dict]:
    """80 rows: FDA 30 (2 dup) · LAW 20 (domestic) · EMA 4 · OTHER 3 sources x 2 · WHO 20."""
    rows = [_row(f"PUB-FDA-{i:03d}", "FDA", "FDA") for i in range(1, 29)]
    rows += [_row("PUB-FDA-029", "FDA", "FDA", "PUB-FDA-001")]
    rows += [_row("PUB-FDA-030", "FDA", "FDA", "PUB-FDA-002")]
    rows += [_row(f"PUB-LAW-{i:03d}", "LAW", "LAW", category="국내") for i in range(1, 21)]
    rows += [_row(f"PUB-EMA-{i:03d}", "EMA", "EMA") for i in range(1, 5)]
    for src in ("OTH-CA", "OTH-AU", "OTH-MY"):
        rows += [_row(f"PUB-{src}-{i:03d}", src, "OTHER") for i in (2, 1)]
    rows += [_row(f"PUB-WHO-{i:03d}", "WHO", "WHO") for i in range(1, 21)]
    assert len(rows) == 80
    return rows


def _codes(sample: s.Sample, stratum: str) -> list[str]:
    return sorted(sample.rows[p.row_no]["site_code"] for p in sample.picks[stratum])


def _parse(data: bytes) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline="")))


def test_equal_interval_formula() -> None:
    assert s.equal_interval(4, 6) == [0, 1, 2, 3]
    assert s.equal_interval(28, 6) == [2, 7, 11, 16, 21, 25]
    assert s.equal_interval(12, 3) == [2, 6, 10]
    with pytest.raises(s.SampleError):
        s.equal_interval(5, 0)


def test_counts_per_stratum_and_order() -> None:
    sample = s.draw(COLUMNS, fake_rows(), per_site=6)
    assert sample.strata == ["FDA", "LAW", "EMA", "OTHER", "WHO"]
    assert {k: len(v) for k, v in sample.picks.items()} == {
        "FDA": 6,
        "LAW": 6,
        "EMA": 4,
        "OTHER": 3,
        "WHO": 6,
    }
    # OTHER: the first sorted row of each source, sources in input order.
    assert _codes(sample, "OTHER") == ["PUB-OTH-AU-001", "PUB-OTH-CA-001", "PUB-OTH-MY-001"]
    assert "곳(출처)마다 1건" in s.to_csv(sample).decode("utf-8")
    assert sample.sizes["FDA"] == (28, 6)  # dup rows are not in the population


def test_dup_rows_are_never_picked() -> None:
    sample = s.draw(COLUMNS, fake_rows(), per_site=30)
    assert "PUB-FDA-029" not in _codes(sample, "FDA")
    assert "PUB-FDA-030" not in _codes(sample, "FDA")
    assert len(sample.picks["FDA"]) == 28


def test_same_input_same_bytes() -> None:
    first = s.to_csv(s.draw(COLUMNS, fake_rows(), per_site=6, must={"PUB-LAW-020": "core"}))
    second = s.to_csv(s.draw(COLUMNS, fake_rows(), per_site=6, must={"PUB-LAW-020": "core"}))
    assert first == second
    assert first.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" not in first
    assert first.endswith(b"\n")
    assert b'"Title, PUB-FDA-' in first  # minimal quoting quotes the comma field only


def test_must_on_a_picked_row_only_changes_pick() -> None:
    base = s.draw(COLUMNS, fake_rows(), per_site=6)
    picked = _codes(base, "LAW")[0]
    sample = s.draw(COLUMNS, fake_rows(), per_site=6, must={picked: "core"})
    assert _codes(sample, "LAW") == _codes(base, "LAW")
    rows = {r["site_code"]: r for r in _parse(s.to_csv(sample))}
    assert (rows[picked]["pick"], rows[picked]["pick_reason"]) == ("must", "core")


def test_must_replaces_the_nearest_slot_with_ties_to_the_smaller_index() -> None:
    # LAW 20 rows, k = 6 -> indices 1, 5, 8, 11, 15, 18 (codes 002, 006, 009, 012, 016, 019).
    base = s.draw(COLUMNS, fake_rows(), per_site=6)
    assert _codes(base, "LAW") == [f"PUB-LAW-{n:03d}" for n in (2, 6, 9, 12, 16, 19)]
    # 007 (index 6): 006 (index 5) is nearest.
    sample = s.draw(COLUMNS, fake_rows(), per_site=6, must={"PUB-LAW-007": "pair"})
    assert _codes(sample, "LAW") == [f"PUB-LAW-{n:03d}" for n in (2, 7, 9, 12, 16, 19)]
    # 004 (index 3): 002 (index 1) and 006 (index 5) are both 2 away -> the smaller index goes.
    sample = s.draw(COLUMNS, fake_rows(), per_site=6, must={"PUB-LAW-004": "pair"})
    assert _codes(sample, "LAW") == [f"PUB-LAW-{n:03d}" for n in (4, 6, 9, 12, 16, 19)]


def test_consecutive_must_rows_do_not_reuse_a_replaced_slot() -> None:
    must = {"PUB-LAW-003": "a", "PUB-LAW-004": "b"}
    sample = s.draw(COLUMNS, fake_rows(), per_site=6, must=must)
    # 003 takes 002's slot (distance 1); 004 cannot take that slot again and takes 006.
    assert _codes(sample, "LAW") == [f"PUB-LAW-{n:03d}" for n in (3, 4, 9, 12, 16, 19)]


def test_must_distance_counts_dup_rows_in_the_index() -> None:
    # FDA sorted with dups: 001..028, 029, 030. A must on 030 (index 29) takes the last slot.
    sample = s.draw(COLUMNS, fake_rows(), per_site=6, must={"PUB-FDA-030": "x"})
    assert "PUB-FDA-030" in _codes(sample, "FDA")
    assert "PUB-FDA-026" not in _codes(sample, "FDA")


def test_swap_after_must() -> None:
    swaps = [{"out_site_code": "PUB-WHO-002", "in_site_code": "PUB-WHO-001", "reason": "format"}]
    sample = s.draw(COLUMNS, fake_rows(), per_site=6, swaps=swaps)
    rows = {r["site_code"]: r for r in _parse(s.to_csv(sample))}
    assert "PUB-WHO-002" not in rows
    assert (rows["PUB-WHO-001"]["pick"], rows["PUB-WHO-001"]["pick_reason"]) == ("swap", "format")


@pytest.mark.parametrize(
    ("swap", "message"),
    [
        ({"out_site_code": "PUB-WHO-003", "in_site_code": "PUB-WHO-001"}, "not in the sample"),
        ({"out_site_code": "PUB-WHO-002", "in_site_code": "PUB-LAW-001"}, "same stratum"),
        ({"out_site_code": "PUB-WHO-002", "in_site_code": "PUB-WHO-006"}, "already in"),
        ({"out_site_code": "PUB-XXX-002", "in_site_code": "PUB-WHO-001"}, "unknown"),
    ],
)
def test_bad_swaps_fail(swap: dict, message: str) -> None:
    with pytest.raises(s.SampleError, match=message):
        s.draw(COLUMNS, fake_rows(), per_site=6, swaps=[swap])


def test_too_many_must_rows_fail() -> None:
    must = {f"PUB-EMA-{i:03d}": "x" for i in range(1, 5)}
    with pytest.raises(s.SampleError, match="stratum EMA: 4 must rows but only 3 picks"):
        s.draw(COLUMNS, fake_rows(), per_site=3, must=must)


def test_unknown_must_and_empty_stratum_fail() -> None:
    with pytest.raises(s.SampleError, match="PUB-NOPE-001"):
        s.draw(COLUMNS, fake_rows(), must={"PUB-NOPE-001": "x"})
    rows = fake_rows()
    rows[5]["stratum"] = ""
    with pytest.raises(s.SampleError, match="line 7: empty stratum"):
        s.draw(COLUMNS, rows)
    rows = fake_rows()
    rows[6]["site_code"] = rows[5]["site_code"]
    with pytest.raises(s.SampleError, match="duplicate site_code"):
        s.draw(COLUMNS, rows)
    with pytest.raises(s.SampleError, match="misses columns: dup_of"):
        s.draw([c for c in COLUMNS if c != "dup_of"], fake_rows())
    with pytest.raises(s.SampleError, match="supports 1 only"):
        s.draw(COLUMNS, fake_rows(), other_per_source=2)


# --- the committed sample (D-031, D-033) ------------------------------------------------------


def test_reproduces_config_s1_sample_byte_for_byte(tmp_path: Path) -> None:
    out = tmp_path / "s1.csv"
    rc = s.main(
        [
            "--input",
            str(baseline_targets(tmp_path)),
            "--must",
            str(REPO_ROOT / "config/s1_must.csv"),
            "--sources",
            str(REPO_ROOT / "config/sources.yaml"),
            "--out",
            str(out),
        ]
    )
    assert rc == 0
    assert out.read_bytes() == (REPO_ROOT / "config/s1_sample.csv").read_bytes()


def test_s1_must_lists_the_must_rows_of_the_sample() -> None:
    rows = _parse((REPO_ROOT / "config/s1_sample.csv").read_bytes())
    must = s.read_must(REPO_ROOT / "config/s1_must.csv")
    assert must == {r["site_code"]: r["pick_reason"] for r in rows if r["pick"] == "must"}
    assert len(must) == 14


def test_reduced_sample_without_must_has_29_rows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = s.main(["--in", str(baseline_targets(tmp_path)), "--per-site", "3"])
    captured = capsys.readouterr()
    assert rc == 0
    assert len(_parse(captured.out.encode("utf-8"))) == 29
    assert "total\t29 (국내 6 · 해외 23)" in captured.err


def test_reduced_sample_with_the_must_list_fails(capsys: pytest.CaptureFixture[str]) -> None:
    rc = s.main(
        [
            "--input",
            str(REPO_ROOT / "config/targets_public.csv"),
            "--per-site",
            "3",
            "--must",
            str(REPO_ROOT / "config/s1_must.csv"),
        ]
    )
    assert rc == 2
    assert "stratum ICH: 4 must rows" in capsys.readouterr().err


def test_bad_must_and_swap_headers_fail(tmp_path: Path) -> None:
    bad = tmp_path / "bad.csv"
    bad.write_text("code,why\nPUB-LAW-001,x\n", encoding="utf-8")
    with pytest.raises(s.SampleError):
        s.read_must(bad)
    with pytest.raises(s.SampleError):
        s.read_swaps(bad)
    good = tmp_path / "swap.csv"
    good.write_text("out_site_code,in_site_code,reason\nA,B,c\n", encoding="utf-8")
    assert s.read_swaps(good)[0]["in_site_code"] == "B"


def test_sources_check_refuses_a_row_of_the_wrong_source(tmp_path: Path) -> None:
    rows = [_row("PUB-FDA-001", "FDA", "FDA"), _row("PUB-EMA-001", "EMA", "EMA")]
    yaml_file = tmp_path / "sources.yaml"
    yaml_file.write_text(
        "sources:\n"
        "  - {source: FDA, site_code_pattern: '^PUB-FDA-'}\n"
        "  - {source: EMA, site_codes: [PUB-EMA-002]}\n",
        encoding="utf-8",
    )
    s.check_sources(rows[:1], yaml_file)
    with pytest.raises(s.SampleError, match="does not match"):
        s.check_sources(rows, yaml_file)
    with pytest.raises(s.SampleError, match=r"not in sources\.yaml"):
        s.check_sources([_row("PUB-WHO-001", "WHO", "WHO")], yaml_file)

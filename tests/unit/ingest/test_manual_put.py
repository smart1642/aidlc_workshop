"""manual_put.py on moto: same shapes as the download Lambda, result row overwrite (06 12)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("moto")

from ingest.collect import manual_put as mp
from ingest.collect.handlers.deps import Deps
from ingest.collect.store import check_contract
from rqa_common.errors import ConfigError, ForbiddenError
from tests.unit.ingest.flow import PDF_B, run_all

RUN = "collect-2026-12-04"
ENV_CTX = "-c allowed_accounts=111111111111"


@pytest.fixture
def pdf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "downloads").mkdir()
    (tmp_path / "downloads" / "a.pdf").write_bytes(PDF_B)
    return Path("downloads/a.pdf")


def test_result_row_of_the_run_is_overwritten(deps: Deps, pdf: Path) -> None:
    _, results, _ = run_all(deps, RUN)
    assert results["PUB-FDA-004"]["status"] == "BLOCKED"
    out = mp.put(
        deps,
        site_code="PUB-FDA-004",
        url="https://docs.example.test/js",
        file=pdf,
        result_run_id=RUN,
        note="from the site menu",
    )
    assert out["status"] == "NEW"
    assert out["batch_run_id"] == RUN + "-2"  # RUN itself is taken by the collect run
    res = deps.store.registry.get("DOC#FDA#FDA-BROWSER", "RES#" + RUN + "#PUB-FDA-004")
    assert res is not None
    assert res["row_status"] == "NEW"
    meta = json.loads(deps.store.objects.get(out["meta_key"]))
    check_contract("raw_meta.schema.json", meta)
    assert meta["collector"]["stage"] == "manual"
    assert meta["trigger"] == "manual"
    assert meta["http"] is None
    assert meta["file_name"] == "a.pdf"
    # same sidecar keys as a file fetched by the download Lambda
    fetched = json.loads(deps.store.objects.get(results["PUB-FDA-001"]["meta_key"]))
    assert set(meta) - {"page"} == set(fetched) - {"page"}
    assert deps.store.registry.get("RUN", "LATEST")["run_id"] == RUN  # not changed
    key = mp.emit_manifest(deps, RUN + "-2")
    manifest = deps.store.get_json(key)
    assert manifest["trigger"] == "manual"
    assert [i["doc_id"] for i in manifest["items"]] == ["FDA-BROWSER"]


def test_batch_run_ids_and_rows_outside_the_list(deps: Deps, pdf: Path) -> None:
    a = mp.put(deps, site_code="PUB-FDA-006", url="https://docs.example.test/hub2", file=pdf)
    assert a["batch_run_id"] == RUN
    same = mp.put(
        deps, site_code="PUB-FDA-006", url="https://docs.example.test/hub2", file=pdf, run_id=RUN
    )
    assert same["status"] == "UNCHANGED"
    with pytest.raises(ConfigError, match="--doc-id and --source"):
        mp.put(deps, site_code="PUB-FDA-999", url="https://docs.example.test/x", file=pdf)
    extra = mp.put(
        deps,
        site_code="PUB-FDA-999",
        url="https://docs.example.test/x",
        file=pdf,
        doc_id="FDA-EXTRA",
        source="FDA",
    )
    assert (extra["doc_id"], extra["status"]) == ("FDA-EXTRA", "NEW")
    with pytest.raises(ForbiddenError):
        mp.put(
            deps,
            site_code="PUB-FDA-006",
            url="https://docs.example.test/hub2",
            file=Path("../outside.pdf"),
        )
    assert mp.emit_manifest(deps, "collect-2026-12-09") == ""


def test_bad_file_is_quarantined(deps: Deps, pdf: Path) -> None:
    pdf.write_bytes(b"<html><body>" + b"login page " * 30 + b"</body></html>")
    out = mp.put(deps, site_code="PUB-FDA-006", url="https://docs.example.test/hub2", file=pdf)
    assert out["status"] == "QUARANTINED"


def test_main(
    deps: Deps, pdf: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CDK_CTX", ENV_CTX)
    args = [
        "--site-code",
        "PUB-FDA-006",
        "--url",
        "https://docs.example.test/hub2",
        "--file",
        str(pdf),
        "--emit-manifest",
    ]
    assert mp.main(args, deps, caller=lambda: "111111111111") == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["status"] == "NEW"
    assert printed["manifest_key"] == "manifests/" + RUN + ".json"
    assert mp.main(args, deps, caller=lambda: "123456789012") == 2
    assert "allowed_accounts" in capsys.readouterr().err

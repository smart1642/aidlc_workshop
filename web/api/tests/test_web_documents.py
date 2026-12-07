"""WB-11 (11-web.md 9 #2 · #3 · 14, D-063 · D-169): documents list, `?key=&as_of=`, diff."""

from __future__ import annotations

from typing import Any

import pytest
from web_helpers import Env, RecordingSql

from rqa_web.services.documents import word_diff

KEY = "MFDS/MFDS-GMP-REG/제12조"
OLD_KEY = "MFDS/MFDS-GMP-REG/제11조"


def clause_row(key: str, version: str, text: str, vf: int, vt: int = 99991231) -> dict[str, Any]:
    return {
        "clause_ver_id": key + "@" + version,
        "clause_key": key,
        "doc_id": "MFDS-GMP-REG",
        "source": "MFDS",
        "section_path": ["제12조"],
        "number": "제12조",
        "version_id": version,
        "version_label": version + " 개정",
        "valid_from": vf,
        "valid_to": vt,
        "published_at": None,
        "effective_override": None,
        "doc_status": "final",
        "version_basis": "effective",
        "window_state": "closed",
        "text_sha": "sha256:" + "0" * 64,
        "file_sha": None,
        "source_url": "https://www.mfds.go.kr/x",
        "trust": "web_official",
        "text": text,
        "text_html": None,
    }


ROWS = {
    OLD_KEY + "@2021-03-01": clause_row(
        OLD_KEY, "2021-03-01", "제조업자는 기록을 3년 보관한다.", 20210301, 20240801
    ),
    KEY + "@2024-08-01": clause_row(KEY, "2024-08-01", "제조업자는 기록을 5년 보관한다.", 20240801),
}


def answer(sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    if "GROUP BY mc.source, mc.doc_id" in sql:
        docs = [{"source": "MFDS", "doc_id": "MFDS-GMP-REG"}, {"source": "FDA", "doc_id": "F-1"}]
        docs = [d for d in docs if not params["agency"] or d["source"] == params["agency"]]
        return docs[params["o"] : params["o"] + params["n"]]
    if "GROUP BY mc.doc_id, mc.version_id" in sql:
        version = {"version_id": "2024-08-01", "version_label": "개정", "valid_from": 20240801}
        version.update(valid_to=99991231, doc_status="final", n_clauses=12, source_url=None)
        return [{"doc_id": d, **version} for d in params["ids"]]
    if "meta.clause_change" in sql:
        if (params["from_ver"], params["to_ver"]) == ("2021-03-01", "2024-08-01"):
            row: dict[str, Any] = {"change_type": "renumbered", "change_class": "substantive"}
            row.update(summary="기간 변경", evidence_from="3년", evidence_to="5년")
            row.update(match_method="similarity", match_score=0.91, confidence=0.8)
            return [{**row, "from_key": OLD_KEY, "run_id": "ingest-2024-08-02"}]
        return []
    if "clause_ver_id = :cvid" in sql:
        row = ROWS.get(params["cvid"])
        return [row] if row else []
    if "mc.valid_to > :as_of" in sql:
        return [r for r in ROWS.values() if r["clause_key"] == params["key"]
                and r["valid_from"] <= params["as_of"] < r["valid_to"]]  # fmt: skip
    if "ORDER BY mc.valid_from DESC, mc.version_id DESC\n" in sql or sql.endswith(
        "version_id DESC"
    ):
        return [r for r in ROWS.values() if r["clause_key"] == params["key"]]
    return []


def _env() -> Env:
    return Env(sql=RecordingSql(answer))


def test_documents_with_versions_and_paging() -> None:
    env = _env()
    first = env.client().get("/api/documents", params={"limit": 1}).json()
    assert [d["doc_id"] for d in first["items"]] == ["MFDS-GMP-REG"]
    assert first["items"][0]["versions"][0] == {
        "version_id": "2024-08-01",
        "version_label": "개정",
        "valid_from": "2024-08-01",
        "valid_to": "9999-12-31",
        "doc_status": "final",
        "source_url": None,
        "n_clauses": 12,
    }
    second = env.client().get("/api/documents", params={"limit": 1, "cursor": first["next_cursor"]})
    assert second.json()["next_cursor"] is None
    fda = env.client().get("/api/documents", params={"agency": "FDA"}).json()["items"]
    assert [d["source"] for d in fda] == ["FDA"]
    r = env.client().get("/api/documents", params={"agency": "mfds"})
    assert (r.status_code, r.json()["error"]["detail"]) == (400, "agency")


def test_clause_by_key_and_as_of() -> None:
    env = _env()
    body = env.client().get("/api/clauses", params={"key": KEY, "as_of": "2025-01-01"}).json()
    assert body["found"] is True
    assert body["clause"]["clause_ver_id"] == KEY + "@2024-08-01"
    assert body["truncated"] is False
    assert [v["version_id"] for v in body["versions"]] == ["2024-08-01"]
    before = env.client().get("/api/clauses", params={"key": KEY, "as_of": "2020-01-01"}).json()
    assert before["found"] is False
    assert before["not_confirmed"] is True
    today = env.client().get("/api/clauses", params={"key": KEY})
    assert today.status_code == 200


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"key": "nope"}, "key"),
        ({"key": KEY, "as_of": "2025-02-30"}, "as_of"),
        ({"key": "A" * 513}, "key"),
    ],
)
def test_bad_key_or_as_of_is_400(params: dict[str, str], field: str) -> None:
    r = _env().client().get("/api/clauses", params=params)
    assert (r.status_code, r.json()["error"]["detail"]) == (400, field)


def test_unknown_key_is_404_and_ver_still_wins() -> None:
    env = _env()
    r = env.client().get("/api/clauses", params={"key": "MFDS/X/제1조"})
    assert r.status_code == 404
    r = env.client().get("/api/clauses", params={"key": KEY, "ver": KEY + "@2024-08-01"})
    assert r.json()["clause_ver_id"] == KEY + "@2024-08-01"  # the phase-1 shape


def test_diff_reads_the_renumbered_old_key_and_change_row() -> None:
    env = _env()
    params = {"key": KEY, "from": "2021-03-01", "to": "2024-08-01"}
    body = env.client().get("/api/clauses/diff", params=params).json()
    assert body["from_key"] == OLD_KEY
    assert body["change"]["change_class"] == "substantive"
    assert {"op": "del", "text": "3년"} in body["diff"]
    assert {"op": "add", "text": "5년"} in body["diff"]
    added = env.client().get("/api/clauses/diff", params={**params, "from": "2019-01-01"}).json()
    assert added["from"] is None
    assert added["change"] is None
    assert added["diff"] == [{"op": "add", "text": "제조업자는 기록을 5년 보관한다."}]


@pytest.mark.parametrize(
    ("params", "status", "detail"),
    [
        ({"key": KEY, "from": "2019-01-01", "to": "2019-02-01"}, 404, None),
        ({"key": KEY, "from": "bad", "to": "2024-08-01"}, 400, "from"),
        ({"key": KEY, "from": "2021-03-01"}, 400, "to"),
        ({"from": "2021-03-01", "to": "2024-08-01"}, 400, "key"),
    ],
)
def test_diff_errors(params: dict[str, str], status: int, detail: str | None) -> None:
    r = _env().client().get("/api/clauses/diff", params=params)
    assert r.status_code == status
    assert r.json()["error"].get("detail") == detail


def test_word_diff_merges_and_keeps_spaces() -> None:
    assert word_diff("a b c", "a x c") == [
        {"op": "eq", "text": "a "},
        {"op": "del", "text": "b"},
        {"op": "add", "text": "x"},
        {"op": "eq", "text": " c"},
    ]
    assert word_diff("", "") == []
    assert word_diff("같다", "같다") == [{"op": "eq", "text": "같다"}]
    removed = word_diff("one two", "")
    assert removed == [{"op": "del", "text": "one two"}]

"""`GET /api/collect/results.csv` (11-web.md 2.4 · 3 · 14): 18 columns, BOM, CRLF, empty 17th and
18th cells, 204 without a run, header only for a run without rows, headers, role."""

from __future__ import annotations

import csv
import io

from web_helpers import RUN, Env, GsiRegistry, res_item

from rqa_common.collect_result import BOM, COLUMNS


def _registry(*items: dict[str, object], latest: str | None = RUN) -> GsiRegistry:
    rows: list[dict[str, object]] = list(items)
    if latest:
        rows.append({"PK": "RUN", "SK": "LATEST", "run_id": latest})
        rows.append({"PK": "RUN#" + latest, "SK": "META", "finished_at": "2026-12-06T01:00:00Z"})
    return GsiRegistry(rows)  # type: ignore[arg-type]


def _parse(body: bytes) -> list[list[str]]:
    assert body.startswith(BOM)
    text = body[len(BOM) :].decode("utf-8")
    assert "\r\n" in text
    assert "\n" not in text.replace("\r\n", "")
    return list(csv.reader(io.StringIO(text, newline="")))


def test_latest_run_csv_with_headers() -> None:
    env = Env(registry=_registry(res_item("PUB-FDA-002"), res_item("PUB-FDA-001", url="=cmd()")))
    r = env.client().get("/api/collect/results.csv")
    assert r.status_code == 200
    assert r.headers["content-type"] == "text/csv; charset=utf-8"
    assert (
        r.headers["content-disposition"] == 'attachment; filename="collect_results_' + RUN + '.csv"'
    )
    assert r.headers["x-run-id"] == RUN
    assert r.headers["x-row-count"] == "2"
    rows = _parse(r.content)
    assert rows[0] == list(COLUMNS)
    assert len(rows[0]) == 18
    assert [row[0] for row in rows[1:]] == ["PUB-FDA-001", "PUB-FDA-002"]
    assert rows[1][1] == "'=cmd()"  # formula guard from collect_result
    assert all(row[16] == "" and row[17] == "" for row in rows[1:])


def test_204_without_any_run_and_unknown_run() -> None:
    env = Env(registry=_registry(latest=None))
    r = env.client().get("/api/collect/results.csv")
    assert (r.status_code, r.content) == (204, b"")
    env = Env(registry=_registry(res_item("PUB-FDA-001")))
    assert (
        env.client()
        .get("/api/collect/results.csv", params={"run_id": "collect-2026-01-01"})
        .status_code
        == 204
    )


def test_run_without_rows_is_header_only() -> None:
    env = Env(registry=_registry())
    r = env.client().get("/api/collect/results.csv")
    assert r.status_code == 200
    assert r.headers["x-row-count"] == "0"
    assert _parse(r.content) == [list(COLUMNS)]


def test_explicit_run_id_and_bad_run_id() -> None:
    old = "collect-2026-12-05"
    registry = _registry(res_item("PUB-FDA-001"), res_item("PUB-FDA-009", run=old))
    registry.items[("RUN#" + old, "META")] = {"PK": "RUN#" + old, "SK": "META"}
    env = Env(registry=registry)
    r = env.client().get("/api/collect/results.csv", params={"run_id": old})
    assert (r.headers["x-run-id"], r.headers["x-row-count"]) == (old, "1")
    bad = env.client().get("/api/collect/results.csv", params={"run_id": "../etc"})
    assert (bad.status_code, bad.json()["error"]["detail"]) == (400, "run_id")


def test_needs_login() -> None:
    assert Env().anonymous().get("/api/collect/results.csv").status_code == 401

"""WB-15 (11-web.md 9 #5 · 14, D-169): latest collect and load, per-source status, new versions."""

from __future__ import annotations

from decimal import Decimal

from web_helpers import RUN, Env, GsiRegistry, res_item

INGEST = "ingest-2026-12-06"


def _registry() -> GsiRegistry:
    return GsiRegistry(
        [
            {"PK": "RUN", "SK": "LATEST", "run_id": RUN},
            {
                "PK": "RUN#" + RUN,
                "SK": "META",
                "result_code": "COLLECT_PARTIAL",
                "counts": {"new": Decimal("1"), "error": Decimal("1")},
                "trigger": "schedule",
            },
            {"PK": "RUN", "SK": "LATEST_INGEST", "run_id": INGEST, "manifest_run_id": RUN},
            {"PK": "RUN#" + INGEST, "SK": "META", "result_code": "OK", "manifest_run_id": RUN},
            res_item("PUB-FDA-001", row_status="NEW", version_name="Rev. 2"),
            res_item("PUB-FDA-002", row_status="ERROR", reason="http_500"),
            res_item("PUB-FDA-003", row_status="BLOCKED", reason="shrink"),
            {**res_item("PUB-MFDS-001", row_status="CHANGED"), "PK": "DOC#MFDS#M-1"},
            {**res_item("PUB-MFDS-002", row_status="UNCHANGED"), "PK": "DOC#MFDS#M-2"},
        ]
    )


def test_latest_runs_sources_and_new_versions() -> None:
    body = Env(registry=_registry()).client().get("/api/revisions").json()
    assert body["collect"]["run_id"] == RUN
    assert body["collect"]["counts"] == {"new": 1, "error": 1}
    assert body["ingest"]["manifest_run_id"] == RUN
    fda, mfds = body["sources"]
    assert fda == {"source": "FDA", "rows": 3, "ok": 1, "failed": 1, "blocked": 1,
                   "new_versions": 1, "structure_changed": 1}  # fmt: skip
    assert (mfds["ok"], mfds["new_versions"]) == (2, 1)
    assert [i["site_code"] for i in body["items"]] == ["PUB-FDA-001", "PUB-MFDS-001"]
    assert body["items"][0]["version_name"] == "Rev. 2"


def test_paging_and_no_run() -> None:
    env = Env(registry=_registry())
    page = env.client().get("/api/revisions", params={"limit": 1}).json()
    assert len(page["items"]) == 1
    rest = env.client().get("/api/revisions", params={"cursor": page["next_cursor"]}).json()
    assert [i["site_code"] for i in rest["items"]] == ["PUB-MFDS-001"]
    empty = Env(registry=GsiRegistry()).client().get("/api/revisions").json()
    assert empty == {"collect": None, "ingest": None, "sources": [], "items": [],
                     "next_cursor": None}  # fmt: skip
    r = env.client().get("/api/revisions", params={"limit": 999})
    assert r.status_code == 400
    assert env.anonymous().get("/api/revisions").status_code == 401

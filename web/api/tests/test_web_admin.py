"""WB-14 Q15 part (11-web.md 9 #7 · 14, D-066 · D-102 · D-169): admin-only views of models and
sources; no PUT of models; reviewer / dev get 403."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from web_helpers import RUN, Env, GsiRegistry, res_item

from rqa_common import models
from rqa_web.services.admin import FakeSsm, load_sources, models_view, sources_view


def test_models_view_lists_every_node_from_ssm() -> None:
    body = Env().client(groups=("admin",)).get("/api/admin/models").json()
    assert [m["node"] for m in body["items"]] == list(models.NODES)
    assert {m["source"] for m in body["items"]} == {"ssm"}
    assert body["editable"] is False
    assert body["source_of_truth"] == "config/models.yaml"
    assert body["allowed"]
    one = Env().client(groups=("admin",)).get("/api/admin/models/compose").json()
    assert [m["node"] for m in one["items"]] == ["compose"]


def test_ssm_failure_falls_back_to_the_models_file() -> None:
    class Down:
        def get_parameter(self, Name: str) -> dict[str, Any]:
            raise OSError("ssm down")

    view = models_view(models.ModelStore(ssm_client=Down()), "router")
    assert view["items"][0]["source"] == "default"
    with pytest.raises(KeyError):
        FakeSsm().get_parameter(Name="/rqa/models/nope")


def test_unknown_node_404_and_no_put() -> None:
    c = Env().client(groups=("admin",))
    assert c.get("/api/admin/models/nope").status_code == 404
    r = c.put("/api/admin/models/compose", json={"model_id": "x"})
    assert (r.status_code, r.json()["error"]["code"]) == (405, "INVALID")


@pytest.mark.parametrize("groups", [("user",), ("reviewer",), ("dev",)])
@pytest.mark.parametrize(
    "path", ["/api/admin/models", "/api/admin/models/query", "/api/admin/sources"]
)
def test_admin_only(groups: tuple[str, ...], path: str) -> None:
    r = Env().client(groups=groups).get(path)
    assert (r.status_code, r.json()["error"]["detail"]) == (403, "role")


def test_sources_view_joins_the_bundle_and_the_registry() -> None:
    registry = GsiRegistry(
        [
            {"PK": "RUN", "SK": "LATEST", "run_id": RUN},
            {"PK": "RUN#" + RUN, "SK": "META", "finished_at": "2026-12-06T00:00:00Z"},
            res_item("PUB-FDA-001"),
            res_item("PUB-FDA-002", row_status="NEW"),
        ]
    )
    now = datetime(2026, 12, 6, 12, 30, tzinfo=UTC)
    view = sources_view(registry, now=now)
    by = {s["source"]: s for s in view["items"]}
    assert set(by) >= {"LAW", "MFDS", "FDA", "EMA"}
    assert by["FDA"]["last_run_rows"] == {"BLOCKED": 1, "NEW": 1}
    assert by["FDA"]["date_rules_approved"] is False
    assert by["LAW"]["same_label_policy"] == load_sources()["defaults"]["same_label_policy"]
    assert by["LAW"]["n_docs"] >= 1
    assert view["run"] == {
        "run_id": RUN,
        "finished_at": "2026-12-06T00:00:00Z",
        "freshness_hours": 12.5,
    }
    api = Env(registry=registry).client(groups=("admin",)).get("/api/admin/sources").json()
    assert api["editable"] is False
    assert len(api["items"]) == len(view["items"])


def test_sources_view_without_run_and_bad_time() -> None:
    data = {"sources": [{"source": "FDA", "date_rules": {"approved": True}}], "defaults": {}}
    view = sources_view(GsiRegistry(), data)
    assert view["run"] is None
    assert view["items"][0]["date_rules_approved"] is True
    meta = {"PK": "RUN#" + RUN, "SK": "META", "finished_at": "not a time"}
    reg = GsiRegistry([{"PK": "RUN", "SK": "LATEST", "run_id": RUN}, meta])
    assert sources_view(reg, data)["run"]["freshness_hours"] is None

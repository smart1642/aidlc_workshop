"""ingest/manifest/handler.py: ValidateManifest of rqa-ingest (07-parse-ingest-kb.md 8.2 #1)."""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from ingest.manifest import handler as H
from rqa_common.adapters.fake import FakeObjectStore, FakeRegistry
from rqa_common.errors import ConfigError, InvalidError
from tests.unit.helpers import EXAMPLES, load_json

KEY = "manifests/collect-2026-12-10.json"


def deps_with(manifest: dict[str, Any], key: str = KEY) -> H.Deps:
    store = FakeObjectStore()
    store.put(key, json.dumps(manifest).encode("utf-8"))
    return H.Deps(store=store, lock_ttl_s=14400, now=lambda: 1_800_000_000.7)


def example() -> dict[str, Any]:
    data: dict[str, Any] = load_json(EXAMPLES / "manifest.json")
    return data


def item(doc_id: str, n: int, **extra: Any) -> dict[str, Any]:
    out = copy.deepcopy(example()["items"][0])
    out.update(doc_id=doc_id, file_sha=str(n) * 64, **extra)
    return out


def test_groups_by_document_in_fetch_order() -> None:
    m = example()
    m["items"] = [
        item("A", 1, fetched_at="2026-12-10T03:00:00Z"),
        item("B", 2),
        item("A", 3, fetched_at="2026-12-10T01:00:00Z"),
        item("C", 4, kind="list_page"),
    ]
    out = H.run({"manifest_key": KEY, "ingest_run_id": "ingest-2026-12-10"}, deps_with(m))
    assert out["manifest_run_id"] == "collect-2026-12-10"
    assert out["ingest_run_id"] == "ingest-2026-12-10"
    assert out["target_account"] == "111111111111"
    assert [g["doc_id"] for g in out["groups"]] == ["A", "B"]
    assert [i["file_sha"][0] for i in out["groups"][0]["items"]] == ["3", "1"]
    assert out["n"] == 3
    assert (out["now_epoch"], out["lock_expires_epoch"]) == (1_800_000_000, 1_800_014_400)


def test_suffix_run_ids_and_no_target_account() -> None:
    m = example()
    m["run_id"] = "collect-2026-12-10-2"
    del m["target_account"]
    key = "manifests/collect-2026-12-10-2.json"
    out = H.run({"manifest_key": key}, deps_with(m, key))
    assert out["ingest_run_id"] == "ingest-2026-12-10-2"
    assert out["target_account"] == ""


def _registry(*sks: str, doc_id: str = "A", source: str = "") -> FakeRegistry:
    reg = FakeRegistry()
    src = source or example()["items"][0]["source"]
    for i, sk in enumerate(sks):
        reg.put({"PK": "DOC#" + src + "#" + doc_id, "SK": sk, "file_sha": str(i + 5) * 64})
    return reg


def test_invalidate_items_resolve_to_registry_versions() -> None:
    """Q09 (07 17.2): the version is found, its document gets a group for Map B."""
    m = example()
    src = m["items"][0]["source"]
    m["items"] = [
        item("A", 1),
        item("Z", 5, action="invalidate", version_id="2024-08-01", reason="wrong file"),
    ]
    deps = deps_with(m)
    deps.registry = _registry("VER#2024-08-01#" + "c" * 64, "VER#2025-01-01#d", doc_id="Z")
    event = {
        "manifest_key": KEY,
        "execution_input": {"manifest_key": KEY, "allow_shrink": " v2 bad "},
    }
    out = H.run(event, deps)
    assert out["invalidations"] == [
        {
            "pk": "DOC#" + src + "#Z",
            "sk": "VER#2024-08-01#" + "c" * 64,
            "doc_id": "Z",
            "version_id": "2024-08-01",
            "reason": "wrong file",
        }
    ]
    assert out["groups"] == [
        {"doc_id": "A", "source": src, "items": out["groups"][0]["items"], "invalidated": []},
        {"doc_id": "Z", "source": src, "items": [], "invalidated": ["2024-08-01"]},
    ]
    assert out["n"] == 1
    assert out["allow_shrink"] == "v2 bad"
    assert out["trigger"] == m["trigger"]


def test_invalidate_picks_the_file_of_a_day_with_two_versions() -> None:
    m = example()
    m["items"] = [item("A", 6, action="invalidate", version_id="2024-08-01", reason="r")]
    deps = deps_with(m)
    deps.registry = _registry("VER#2024-08-01#a", "VER#2024-08-01#b")  # file_sha 5..., 6...
    out = H.run({"manifest_key": KEY, "execution_input": {"manifest_key": KEY}}, deps)
    assert out["allow_shrink"] == "none"  # Glue gets no empty argument
    assert out["invalidations"][0]["sk"] == "VER#2024-08-01#b"
    assert out["groups"][0]["items"] == []
    assert out["groups"][0]["invalidated"] == ["2024-08-01"]


def test_invalidate_errors() -> None:
    m = example()
    m["items"] = [item("A", 5, action="invalidate", version_id="2024-08-01", reason="r")]
    with pytest.raises(ConfigError, match="registry"):
        H.run({"manifest_key": KEY}, deps_with(m))
    deps = deps_with(m)
    deps.registry = _registry()
    with pytest.raises(H.InvalidateTargetNotFound, match="invalidate_target_not_found"):
        H.run({"manifest_key": KEY}, deps)
    m["items"][0]["reason"] = ""
    deps = deps_with(m)
    deps.registry = _registry("VER#2024-08-01#a")
    with pytest.raises(InvalidError, match="version_id and reason"):
        H.run({"manifest_key": KEY}, deps)
    with pytest.raises(InvalidError, match="allow_shrink"):
        H.run({"manifest_key": KEY, "allow_shrink": "x" * 501}, deps_with(example()))


@pytest.mark.parametrize(
    ("event", "change", "message"),
    [
        ({"manifest_key": "raw/x.json"}, {}, "manifest_key"),
        ({"manifest_key": KEY, "ingest_run_id": "ingest-2026-12-11"}, {}, "does not match"),
        ({"manifest_key": KEY}, {"run_id": "backfill-2026-12-10"}, "collect-YYYY"),
        ({"manifest_key": KEY}, {"items": [{"doc_id": "A"}]}, "contract"),
    ],
)
def test_rejects(event: dict[str, Any], change: dict[str, Any], message: str) -> None:
    m = {**example(), **change}
    with pytest.raises(InvalidError, match=message):
        H.run(event, deps_with(m))


def test_from_env_uses_the_fake_profile(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RQA_RUNTIME_PROFILE", "fake")
    deps = H.from_env()
    assert deps.lock_ttl_s == 14400
    assert isinstance(deps.store, FakeObjectStore)

"""scripts/contract_compat.py: backward compatibility of the contracts (05-contracts.md 1.3).

Runs the checker on the repository (must pass) and on deliberately broken copies (must fail).
"""

from __future__ import annotations

import copy
import importlib.util
import json
import shutil
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.unit.helpers import CONTRACTS, REPO_ROOT, load_json

pytest.importorskip("jsonschema")


def _load() -> ModuleType:
    path = REPO_ROOT / "scripts/contract_compat.py"
    spec = importlib.util.spec_from_file_location("contract_compat", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cc = _load()


def test_repository_contracts_are_backward_compatible() -> None:
    assert cc.check(CONTRACTS) == []
    assert cc.main([str(CONTRACTS)]) == 0


def test_manifest_history_holds_the_1_0_copies() -> None:
    hist = CONTRACTS / "examples/history"
    assert load_json(hist / "manifest@1.0.json")["schema_version"] == "1.0"
    old = load_json(hist / "manifest@1.0.schema.json")
    assert "x-schema-version" not in old
    assert load_json(CONTRACTS / "manifest.schema.json")["x-schema-version"] == "1.1"


def _tree(tmp_path: Path, edit: Any) -> Path:
    root = tmp_path / "contracts"
    (root / "examples/history").mkdir(parents=True)
    for name in ("manifest.schema.json",):
        shutil.copy(CONTRACTS / name, root / name)
    for p in (CONTRACTS / "examples/history").glob("manifest@*"):
        shutil.copy(p, root / "examples/history" / p.name)
    schema = load_json(root / "manifest.schema.json")
    edit(schema)
    (root / "manifest.schema.json").write_text(json.dumps(schema), encoding="utf-8")
    return root


def _item(schema: dict[str, Any]) -> dict[str, Any]:
    return schema["properties"]["items"]["items"]  # type: ignore[no-any-return]


@pytest.mark.parametrize(
    ("edit", "finding"),
    [
        (lambda s: _item(s)["required"].append("title"), "required changed"),
        (lambda s: s["required"].append("created_at"), "required changed"),
        (lambda s: _item(s)["properties"]["action"]["enum"].remove("invalidate"), "enum values"),
        (lambda s: _item(s)["properties"].pop("mime"), "property dropped"),
        (lambda s: _item(s)["properties"]["needs_ocr"].update(type="string"), "type changed"),
        (lambda s: s.update({"x-schema-version": "0.9"}), "not a 1.x"),
        (lambda s: s["properties"]["trigger"]["enum"].remove("email"), "enum values"),
    ],
)
def test_breaking_changes_are_caught(tmp_path: Path, edit: Any, finding: str) -> None:
    findings = cc.check(_tree(tmp_path, edit))
    assert any(finding in f for f in findings), findings
    assert cc.main([str(tmp_path / "contracts")]) == 1


def test_old_example_must_pass_and_names_are_checked(tmp_path: Path) -> None:
    root = _tree(tmp_path, lambda s: s["properties"]["run_id"].update(pattern="^x$"))
    findings = cc.check(root)
    assert any("old example fails" in f for f in findings), findings
    (root / "examples/history/badname.json").write_text("{}", encoding="utf-8")
    (root / "examples/history/gone@1.0.json").write_text("{}", encoding="utf-8")
    findings = cc.check(root)
    assert any("badname.json: not" in f for f in findings)
    assert any("no current schema" in f for f in findings)


def test_compatible_additions_pass(tmp_path: Path) -> None:
    def add(s: dict[str, Any]) -> None:
        _item(s)["properties"]["extra"] = {"type": "string"}
        _item(s)["properties"]["action"]["enum"].append("archive")
        _item(s)["properties"]["needs_ocr"]["type"] = ["boolean", "null"]
        s["x-schema-version"] = "1.2"

    assert cc.check(_tree(tmp_path, add)) == []


def test_compare_follows_refs_and_tolerates_dropped_enum() -> None:
    old = {"$defs": {"a": {"enum": ["x", "y"]}}, "properties": {"f": {"$ref": "#/$defs/a"}}}
    new = copy.deepcopy(old)
    new["$defs"]["a"]["enum"] = ["x"]
    assert cc.compare(old, new) == ['$.f: enum values dropped ["y"]']
    loose = {"properties": {"f": {"type": "string"}}}
    assert cc.compare({"properties": {"f": {"enum": ["x"]}}}, loose) == []
    assert cc.check(Path("/nonexistent")) == []


def test_history_in_a_sub_folder_maps_to_the_sub_folder_schema(tmp_path: Path) -> None:
    root = tmp_path / "contracts"
    hist = root / "examples/history/tool_outputs"
    hist.mkdir(parents=True)
    (root / "tool_outputs").mkdir()
    name = "tool_outputs/revision_chain"
    shutil.copy(CONTRACTS / (name + ".schema.json"), root / (name + ".schema.json"))
    for p in (CONTRACTS / "examples/history/tool_outputs").glob("revision_chain@*"):
        shutil.copy(p, hist / p.name)
    assert cc.check(root) == []
    schema = load_json(root / (name + ".schema.json"))
    schema["properties"]["steps"]["items"]["properties"].pop("text_sha")
    (root / (name + ".schema.json")).write_text(json.dumps(schema), encoding="utf-8")
    findings = cc.check(root)
    assert any(f.startswith("tool_outputs/revision_chain@1.0.schema.json") for f in findings)
    assert any("text_sha: property dropped" in f for f in findings)


def test_p06_bumps_have_1_0_copies() -> None:
    hist = CONTRACTS / "examples/history"
    for name in (
        "sse_events",
        "tool_outputs/search_clauses",
        "tool_outputs/get_clause",
        "tool_outputs/revision_chain",
    ):
        assert (hist / (name + "@1.0.schema.json")).is_file(), name
        assert (hist / (name + "@1.0.json")).is_file(), name
        # 1.1 from P06; search_clauses is 1.2 since Q11
        assert load_json(CONTRACTS / (name + ".schema.json"))["x-schema-version"] in ("1.1", "1.2")


def test_q02_sources_bump_has_a_1_0_copy() -> None:
    # Q02 (05-contracts.md 10 · 11): sources.schema.json 1.1 adds optional keys only
    hist = CONTRACTS / "examples/history"
    assert (hist / "sources@1.0.schema.json").is_file()
    assert (hist / "sources@1.0.json").is_file()
    # Q10 (D-045): 1.2 adds the optional doc row key `replaces`, with a 1.1 copy
    assert (hist / "sources@1.1.schema.json").is_file()
    assert load_json(CONTRACTS / "sources.schema.json")["x-schema-version"] == "1.2"
    assert cc.check(CONTRACTS) == []

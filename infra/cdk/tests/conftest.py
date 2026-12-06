"""Synth helpers for infra/cdk/tests (AWS calls 0, no Docker). Account 111111111111 is the fake
test placeholder (13-infra-security-ops.md 1.3), never a real account."""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from aws_cdk import App, Stack
from aws_cdk.assertions import Template

CDK_DIR = Path(__file__).resolve().parents[1]
ACCOUNT = "111111111111"
OTHER_ACCOUNT = "123456789012"
# Fake repository for the GitHub OIDC roles (feature oidc_ci, Q17); a real one is passed with -c.
GITHUB_REPO = "example-owner/rqa"

# Every Synth writes a cloud assembly under the temp dir; removed at session end.
_OUTDIRS: list[str] = []


def load_app_module() -> Any:
    spec = importlib.util.spec_from_file_location("rqa_cdk_app", CDK_DIR / "app.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def base_context(**overrides: Any) -> dict[str, Any]:
    context = dict(json.loads((CDK_DIR / "cdk.json").read_text(encoding="utf-8"))["context"])
    context.update({"account": ACCOUNT, "allowed_accounts": ACCOUNT, "github_repo": GITHUB_REPO})
    context.update(overrides)
    return {k: v for k, v in context.items() if v is not None}


class Synth:
    """One synthesized app: stacks by id, templates and assertion helpers."""

    def __init__(self, **context: Any) -> None:
        outdir = tempfile.mkdtemp(prefix="cdkout-")
        _OUTDIRS.append(outdir)
        self.app = App(context=base_context(**context), outdir=outdir)
        load_app_module().build(self.app)
        self.assembly = self.app.synth()

    def stack(self, stack_id: str) -> Stack:
        child = self.app.node.find_child(stack_id)
        assert isinstance(child, Stack)
        return child

    def template(self, stack_id: str) -> Template:
        return Template.from_stack(self.stack(stack_id))

    def raw(self, stack_id: str) -> dict[str, Any]:
        return dict(self.assembly.get_stack_by_name(stack_id).template)

    def stack_ids(self) -> list[str]:
        return sorted(s.stack_name for s in self.assembly.stacks)

    def resources(self, stack_id: str, type_: str | None = None) -> dict[str, dict[str, Any]]:
        res = self.raw(stack_id).get("Resources", {})
        return {k: v for k, v in res.items() if type_ is None or v["Type"] == type_}


def _load_build_script() -> Any:
    path = CDK_DIR.parents[1] / "scripts" / "build_lambdas.py"
    spec = importlib.util.spec_from_file_location("build_lambdas", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["build_lambdas"] = module  # dataclasses look the module up
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session", autouse=True)
def collect_bundle(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """Sources-only bundles (no dependency install) as the Lambda and Glue assets of the tests:
    collect + manifest + compare + guard + tools Lambdas and build/glue (no rqa_common wheel)."""
    from rqa_cdk.stacks import agent, ingest

    script = _load_build_script()
    out = tmp_path_factory.mktemp("lambda")
    paths = {b.name: script.build(b, out, sources_only=True) for b in script.BUNDLES}
    glue = script.build_glue(tmp_path_factory.mktemp("glue") / "glue", sources_only=True)
    saved = (
        ingest.COLLECT_BUNDLE,
        ingest.MANIFEST_BUNDLE,
        ingest.COMPARE_BUNDLE,
        ingest.GUARD_BUNDLE,
        ingest.GLUE_BUNDLE,
        agent.TOOLS_BUNDLE,
    )
    ingest.COLLECT_BUNDLE = paths["collect"]
    agent.TOOLS_BUNDLE = paths["tools"]
    ingest.MANIFEST_BUNDLE = paths["manifest"]
    ingest.COMPARE_BUNDLE = paths["compare"]
    ingest.GUARD_BUNDLE = paths["guard"]
    ingest.GLUE_BUNDLE = glue
    yield paths["collect"]
    (
        ingest.COLLECT_BUNDLE,
        ingest.MANIFEST_BUNDLE,
        ingest.COMPARE_BUNDLE,
        ingest.GUARD_BUNDLE,
        ingest.GLUE_BUNDLE,
        agent.TOOLS_BUNDLE,
    ) = saved


@pytest.fixture(scope="session", autouse=True)
def _remove_synth_outdirs() -> Iterator[None]:
    """Delete every synth output directory once the session ends."""
    yield
    while _OUTDIRS:
        shutil.rmtree(_OUTDIRS.pop(), ignore_errors=True)


@pytest.fixture(scope="session")
def dev() -> Synth:
    return Synth()


@pytest.fixture(scope="session")
def prodlike() -> Synth:
    return Synth(profile="prodlike", nag_level="error")


@pytest.fixture
def synth() -> Callable[..., Synth]:
    return Synth

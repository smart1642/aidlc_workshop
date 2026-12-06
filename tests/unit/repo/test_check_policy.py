"""scripts/check-policy.sh checks 6 (fixture size and format, 15-test-strategy 8 #11) and 7 (CDK).

Runs the real script inside a throw-away git repository (no network).
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from tests.unit.helpers import REPO_ROOT

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")


def _repo(tmp_path: Path, files: dict[str, bytes]) -> Path:
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    shutil.copy(REPO_ROOT / "scripts/check-policy.sh", root / "scripts/check-policy.sh")
    for rel, data in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    git = ["git", "-c", "init.defaultBranch=main"]
    subprocess.run([*git, "init", "-q"], cwd=root, check=True)  # noqa: S603
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)  # noqa: S607
    return root


def _run(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", "scripts/check-policy.sh"],  # noqa: S607
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )


BIG = b"x" * 51201


def test_small_fixtures_and_golden_pdf_pass(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        {
            "tests/fixtures/a.txt": b"x" * 51200,
            "tests/golden/parse/sample.pdf": b"%PDF-1.4 fake",
            "docs/big.md": BIG,  # size rule covers test fixture folders only
        },
    )
    result = _run(root)
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(
    "rel",
    ["tests/fixtures/big.txt", "kg/tests/big.json", "contracts/examples/big.json"],
)
def test_big_fixture_fails(tmp_path: Path, rel: str) -> None:
    result = _run(_repo(tmp_path, {rel: BIG}))
    assert result.returncode == 1
    assert "FAIL [fixture] " + rel in result.stdout


@pytest.mark.parametrize("rel", ["tests/fixtures/a.pdf", "docs/a.hwp", "tests/golden/a.HWPX"])
def test_document_outside_golden_parse_fails(tmp_path: Path, rel: str) -> None:
    result = _run(_repo(tmp_path, {rel: b"fake"}))
    assert result.returncode == 1
    assert "FAIL [fixture] " + rel in result.stdout


@pytest.mark.parametrize(
    "rel",
    [
        "infra/cdk/cdk.context.json",
        "cdk-outputs.json",
        "infra/cdk/cdk-outputs-dev.json",
        "a.local.json",
    ],
)
def test_cdk_local_files_fail(tmp_path: Path, rel: str) -> None:
    result = _run(_repo(tmp_path, {rel: b"{}"}))
    assert result.returncode == 1
    assert "FAIL [cdkfile] " + rel in result.stdout


def test_cdk_json_and_package_files_pass(tmp_path: Path) -> None:
    files = {"infra/cdk/cdk.json": b"{}", "infra/cdk/package-lock.json": b"{}"}
    assert _run(_repo(tmp_path, files)).returncode == 0


# --- 8. sources.yaml policy (06-collect-dates.md 3.1, P02) ------------------------------------


def test_committed_sources_yaml_passes(tmp_path: Path) -> None:
    files = {"config/sources.yaml": (REPO_ROOT / "config/sources.yaml").read_bytes()}
    result = _run(_repo(tmp_path, files))
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("defaults:\n  robots: {respect: false}\n", "robots.respect"),
        ("defaults:\n  robots:\n    respect: False\n", "robots.respect"),
        ("docs:\n  - doc_id: A\n    robots_override: true\n    reason: x\n", "robots_override"),
        ('defaults:\n  user_agent: "rqa-collector/{version} (+ops@corp.example)"\n', "e-mail"),
        ("sources:\n  - allowed_domains: [www.example.org, '*.example.org']\n", "wildcard"),
        (
            "sources:\n  - allowed_domains:\n      - www.example.org\n      - '*.cdn.example'\n",
            "wildcard",
        ),
    ],
)
def test_bad_sources_yaml_fails(tmp_path: Path, text: str, why: str) -> None:
    result = _run(_repo(tmp_path, {"config/sources.yaml": text.encode()}))
    assert result.returncode == 1
    assert "FAIL [sources] config/sources.yaml" in result.stdout
    assert why in result.stdout


def test_sources_rules_ignore_comments_and_other_files(tmp_path: Path) -> None:
    files = {
        "config/sources.yaml": b"# robots_override is not allowed before Q02\n"
        b"defaults:\n  robots: {respect: true}  # respect: false is refused\n"
        b"sources:\n  - allowed_domains: [www.example.org]\n    attribution: x\n",
        "docs/notes.md": b"robots_override and respect: false in prose\n",
    }
    result = _run(_repo(tmp_path, files))
    assert result.returncode == 0, result.stdout

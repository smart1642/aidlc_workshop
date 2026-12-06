"""`make build-lambdas`: zip Lambda folders under build/lambda/<name> (03-architecture.md 3.3).

    uv run python scripts/build_lambdas.py [--sources-only] [--out build/lambda]

Per bundle: `uv export --only-group <group>` -> `uv pip install --target build/lambda/<name>
--python-platform aarch64-manylinux_2_28 --python-version 3.12 --only-binary :all:` with the
rqa_common wheel, then the source folders copied at their repo paths
(build/lambda/collect/ingest/collect/...) plus the data files read through bundle_path().
`--sources-only` skips the dependency install (CDK synth tests: the asset only has to exist).
P02 has one bundle, `collect` (the 4 rqa-collect-* functions share it).
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "tests")
# Lambda python3.12 runs on Amazon Linux 2023 (glibc 2.34). manylinux_2_28 rather than the
# baseline's manylinux2014: pillow (a pdfplumber dependency) has no manylinux2014 aarch64 wheel
# (D-112).
PLATFORM = "aarch64-manylinux_2_28"


@dataclass(frozen=True)
class Bundle:
    name: str
    group: str
    packages: tuple[
        str, ...
    ]  # folders copied at their repo paths (each with its parents' __init__)
    data: tuple[str, ...]  # glob patterns of data files, repo-relative


BUNDLES = (
    Bundle(
        name="collect",
        group="collect",
        packages=("ingest/collect",),
        data=("config/*.yaml", "config/*.csv", "contracts/*.schema.json"),
    ),
)


def copy_sources(bundle: Bundle, target: Path, repo: Path = REPO) -> None:
    for package in bundle.packages:
        parts = Path(package).parts
        for i in range(1, len(parts)):
            init = repo.joinpath(*parts[:i], "__init__.py")
            if init.is_file():
                dest = target.joinpath(*parts[:i], "__init__.py")
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(init, dest)
        shutil.copytree(repo / package, target / package, ignore=IGNORE, dirs_exist_ok=True)
    for pattern in bundle.data:
        for path in sorted(repo.glob(pattern)):
            dest = target / path.relative_to(repo)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)


def _run(cmd: Sequence[str]) -> None:
    print("+ " + " ".join(cmd), flush=True)
    subprocess.run(list(cmd), check=True, cwd=REPO)  # noqa: S603 - fixed uv commands only


def install_deps(bundle: Bundle, target: Path, work: Path) -> None:
    req = work / (bundle.name + ".requirements.txt")
    dist = work / "dist"
    _run(
        [
            "uv",
            "export",
            "--locked",
            "--only-group",
            bundle.group,
            "--no-hashes",
            "--no-emit-project",
            "--format",
            "requirements.txt",
            "-o",
            str(req),
        ]
    )
    shutil.rmtree(dist, ignore_errors=True)
    _run(["uv", "build", "--package", "rqa-common", "--wheel", "--out-dir", str(dist)])
    wheels = sorted(dist.glob("rqa_common-*.whl"))
    _run(
        [
            "uv",
            "pip",
            "install",
            "--quiet",
            "--target",
            str(target),
            "--python-platform",
            PLATFORM,
            "--python-version",
            "3.12",
            "--only-binary",
            ":all:",
            "-r",
            str(req),
            *map(str, wheels),
        ]
    )


def build(bundle: Bundle, out: Path, *, sources_only: bool = False) -> Path:
    target = out / bundle.name
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    if not sources_only:
        install_deps(bundle, target, out)
    copy_sources(bundle, target)
    return target


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--out", type=Path, default=REPO / "build" / "lambda")
    ap.add_argument("--sources-only", action="store_true")
    args = ap.parse_args(argv)
    for bundle in BUNDLES:
        path = build(bundle, args.out, sources_only=args.sources_only)
        n = sum(1 for p in path.rglob("*") if p.is_file())
        print("build-lambdas: " + bundle.name + " -> " + str(path) + " (" + str(n) + " files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

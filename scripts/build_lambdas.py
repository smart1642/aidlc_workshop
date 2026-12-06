"""`make build-lambdas`: zip Lambda folders under build/lambda/<name> (03-architecture.md 3.3).

    uv run python scripts/build_lambdas.py [--sources-only] [--out build/lambda]

Per bundle: `uv export --only-group <group>` -> `uv pip install --target build/lambda/<name>
--python-platform aarch64-manylinux_2_28 --python-version 3.12 --only-binary :all:` with the
rqa_common wheel, then the source folders copied at their repo paths
(build/lambda/collect/ingest/collect/...) plus the data files read through bundle_path().
`--sources-only` skips the dependency install (CDK synth tests: the asset only has to exist).
Bundles: `collect` (P02, the 4 rqa-collect-* functions share it), `manifest` (P05), `compare`
(Q08, Map B: ingest/compare + glue/ + kg/, the `manifest` dependency group), `guard` (Q09,
Guardrails G3: ingest/guard + glue/ + kg/, the same group) and `tools` (Q13, the two tool
Lambdas: tools/ + kg/, the `tools` group). The parse
Lambda is a container image (ingest/parse/Dockerfile), not a bundle here.

P05 also writes the Glue assets (Q08: one bundle for `rqa-glue-abox-load` and
`rqa-glue-curated-build`) to build/glue (03-architecture.md 3.3): the script
`load.py`, `rqa_glue.zip` (glue/ + kg/ + config/, read by `glue.load.ensure_bundle_root`), the
rqa_common wheel (skipped with `--sources-only`) and `glue.json` (the file list and the
`--additional-python-modules` pins from common/constraints-glue.txt) that the CDK reads.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import zipfile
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
    Bundle(
        name="manifest",
        group="manifest",
        packages=("ingest/manifest",),
        data=("config/*.yaml", "config/*.csv", "contracts/*.schema.json"),
    ),
    # Map B (Q08, rqa-compare-lambda): ingest/compare reuses glue/ (plan, change file format)
    # and kg/ (key stability); the prompts come with the ingest/compare folder.
    Bundle(
        name="compare",
        group="manifest",
        packages=("ingest/compare", "glue", "kg"),
        data=("config/*.yaml", "config/*.csv", "contracts/*.schema.json"),
    ),
    # Guardrails G3 (Q09, rqa-guard-lambda): ingest/guard reads the load's version list (glue/).
    Bundle(
        name="guard",
        group="manifest",
        packages=("ingest/guard", "glue", "kg"),
        data=("config/*.yaml", "config/*.csv", "contracts/*.schema.json"),
    ),
    # Q13 tool Lambdas (rqa-tools-search · rqa-tools-graph share it): tools/ (gateway_tools.json
    # inside) + kg/ (TBox, presence schema, graph SQL).
    Bundle(
        name="tools",
        group="tools",
        packages=("tools", "kg"),
        data=("config/*.yaml", "contracts/*.schema.json", "contracts/tool_outputs/*.json"),
    ),
)
GLUE_SCRIPT = "load.py"
GLUE_ZIP = "rqa_glue.zip"
GLUE_MANIFEST = "glue.json"
GLUE_PACKAGES = ("glue", "kg")
GLUE_CONSTRAINTS = "common/constraints-glue.txt"
ZIP_TIME = (2020, 1, 1, 0, 0, 0)  # fixed entry time: the same sources give the same asset hash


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


def _glue_files(repo: Path) -> list[Path]:
    files: list[Path] = []
    for package in GLUE_PACKAGES:
        for path in sorted((repo / package).rglob("*")):
            rel = path.relative_to(repo).parts
            if path.is_file() and not {"tests", "__pycache__"} & set(rel) and path.suffix != ".pyc":
                files.append(path)
    files += [p for p in sorted((repo / "config").rglob("*")) if p.is_file()]
    return files


def write_glue_zip(target: Path, repo: Path = REPO) -> int:
    """glue/ + kg/ (tests left out) + config/ at their repo paths, fixed entry times."""
    files = _glue_files(repo)
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            info = zipfile.ZipInfo(path.relative_to(repo).as_posix(), date_time=ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, path.read_bytes())
    return len(files)


def glue_modules(repo: Path = REPO) -> list[str]:
    """`name==version` lines of common/constraints-glue.txt (comments and blanks dropped)."""
    out = []
    for line in (repo / GLUE_CONSTRAINTS).read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            if "==" not in line:
                raise ValueError(GLUE_CONSTRAINTS + ": pin every module with ==: " + line)
            out.append(line)
    return out


def build_glue(out: Path, *, sources_only: bool = False, repo: Path = REPO) -> Path:
    """build/glue: script, rqa_glue.zip, rqa_common wheel, glue.json."""
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    shutil.copy2(repo / "glue" / GLUE_SCRIPT, out / GLUE_SCRIPT)
    write_glue_zip(out / GLUE_ZIP, repo)
    wheels: list[str] = []
    if not sources_only:
        _run(["uv", "build", "--package", "rqa-common", "--wheel", "--out-dir", str(out)])
        wheels = sorted(p.name for p in out.glob("rqa_common-*.whl"))
    manifest = {
        "script": GLUE_SCRIPT,
        "extra_py_files": [GLUE_ZIP, *wheels],
        "additional_python_modules": glue_modules(repo),
    }
    (out / GLUE_MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--out", type=Path, default=REPO / "build" / "lambda")
    ap.add_argument("--glue-out", type=Path, default=REPO / "build" / "glue")
    ap.add_argument("--sources-only", action="store_true")
    args = ap.parse_args(argv)
    for bundle in BUNDLES:
        path = build(bundle, args.out, sources_only=args.sources_only)
        n = sum(1 for p in path.rglob("*") if p.is_file())
        print("build-lambdas: " + bundle.name + " -> " + str(path) + " (" + str(n) + " files)")
    glue = build_glue(args.glue_out, sources_only=args.sources_only)
    print("build-lambdas: glue -> " + str(glue))
    return 0


if __name__ == "__main__":
    sys.exit(main())

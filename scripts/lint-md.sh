#!/usr/bin/env bash
# Markdown check for team documents (config: .markdownlint-cli2.yaml; AI-DLC outputs are excluded there).
# Needs Node (.nvmrc). The tool version is pinned here and in CI, so everyone gets the same result.
#
# Usage: bash scripts/lint-md.sh [--fix]
set -eu
cd "$(git rev-parse --show-toplevel)"
MARKDOWNLINT_CLI2_VERSION=0.24.2

command -v npx >/dev/null 2>&1 || { echo "lint-md: Node/npx 가 없습니다 (.nvmrc 버전 설치, docs/guide/git-commands.md 0절)"; exit 2; }
exec npx --yes "markdownlint-cli2@${MARKDOWNLINT_CLI2_VERSION}" "$@" "**/*.md" "#node_modules"

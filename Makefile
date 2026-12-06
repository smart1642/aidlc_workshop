# rqa make targets (agent-docs/design/03-architecture.md 7.3, D-025). `make help` lists them.
# P00 targets: sync lint fmt typecheck test test-py39 contracts synth check audit.
# Later cards add: outputs env deploy leftovers (P01) · pause down build-lambdas (P02) · ...
SHELL := bash
.SHELLFLAGS := -eu -o pipefail -c
.DEFAULT_GOAL := help

UV ?= uv
# Marker expression of the PR test run (15-test-strategy.md 9).
TEST_MARKERS ?= not live and not aws and not golden and not pg
# 3.9 runtime check (03-architecture.md 2.5): wheel + constraints in a venv outside the workspace.
PY39 ?= 3.9
PY39_PYTEST ?= pytest==8.4.2
PY39_DIR := build/py39
# make synth (P01): fake account and phase (03-architecture.md 7.3).
SYNTH_ACCOUNT ?= 111111111111
PHASE ?= 1

.PHONY: help sync lint fmt typecheck test test-py39 test-pg contracts synth policy lint-md check audit

help: ## Show the targets
	@grep -hE '^[a-z0-9-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-10s %s\n", $$1, $$2}'

sync: ## Install every dependency group from uv.lock (uv sync --locked --all-groups)
	$(UV) sync --locked --all-groups

lint: ## ruff check + ruff format --check + import direction (lint-imports)
	$(UV) run ruff check .
	$(UV) run ruff format --check .
	$(UV) run lint-imports

fmt: ## Format and auto-fix (ruff format + ruff check --fix)
	$(UV) run ruff format .
	$(UV) run ruff check --fix .

typecheck: ## mypy --strict on common/rqa_common and infra/cdk/rqa_cdk
	$(UV) run mypy

test: ## Unit tests without live/aws/golden/pg, line coverage 80% or more
	$(UV) run pytest -m "$(TEST_MARKERS)" --cov --cov-report=term

test-py39: ## rqa_common wheel in a Python 3.9 venv + tests marked py39
	rm -rf $(PY39_DIR)
	$(UV) build --package rqa-common --wheel --out-dir $(PY39_DIR)/dist
	$(UV) venv --quiet --python $(PY39) $(PY39_DIR)/venv
	$(UV) pip install --quiet --python $(PY39_DIR)/venv/bin/python \
	  -c common/constraints-glue.txt $(PY39_DIR)/dist/rqa_common-*.whl pyyaml $(PY39_PYTEST)
	$(PY39_DIR)/venv/bin/python -m pytest -m py39 -p no:cacheprovider \
	  -o addopts="--strict-markers -ra" tests/unit

test-pg: ## pg tests (migrations apply/rollback/apply, pg_local) on RQA_TEST_PG_DSN, coverage 80%
	@test -n "$${RQA_TEST_PG_DSN:-}" || { echo "test-pg: RQA_TEST_PG_DSN 필요 (docs/guide/make.md)"; exit 2; }
	$(UV) run pytest -m pg --cov --cov-config=tests/pg.coveragerc --cov-report=term

contracts: ## Schemas, examples and Pydantic models agree (tests/unit/contracts)
	$(UV) run pytest -q tests/unit/contracts tests/unit/common/test_schemas_read.py

synth: ## cdk synth with a fake account; skipped until infra/cdk/app.py exists (P01)
	@if [ -f infra/cdk/app.py ]; then \
	  cd infra/cdk && npm ci && npx cdk synth -c account=$(SYNTH_ACCOUNT) \
	    -c allowed_accounts=$(SYNTH_ACCOUNT) -c phase=$(PHASE); \
	else \
	  echo "synth: 건너뜀 (infra/cdk/app.py 없음 - P01에서 생김)"; \
	fi

policy: ## Repository policy check (scripts/check-policy.sh)
	bash scripts/check-policy.sh

lint-md: ## Markdown check (scripts/lint-md.sh, needs Node)
	bash scripts/lint-md.sh

check: lint typecheck test contracts synth policy lint-md ## Everything a PR needs (run before push)
	@echo "check: OK"

audit: ## Vulnerabilities (pip-audit, needs network) + licence gate (scripts/check_deps.py)
	mkdir -p build
	$(UV) export --locked --all-groups --no-emit-workspace --format requirements.txt \
	  --output-file build/requirements-audit.txt --quiet
	$(UV) run pip-audit --strict --requirement build/requirements-audit.txt --disable-pip --require-hashes
	$(UV) run python scripts/check_deps.py

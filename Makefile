# rqa make targets (agent-docs/design/03-architecture.md 7.3, D-025). `make help` lists them.
# P00 targets: sync lint fmt typecheck test test-py39 contracts synth check audit.
# P01 targets: test-pg + the deploy lifecycle (people only, scripts/ops.sh; agents never run them).
# P02 targets: build-lambdas (synth depends on it).
# P04 targets: engine-smoke (kordoc on the local Node, needs npm network) · build-images (people only).
# P05 targets: export restore (people only, scripts/ops/backup.py through scripts/ops.sh).
# P07 targets: web (SPA lint/test/build on Node from .nvmrc, CI job `web`) · web-local (fake API on 8080).
# Q18 target: export-full (people only, Aurora + registry -> s3 export/<id>/, scripts/ops/backup.py).
# Later cards add theirs.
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
# make synth (P01): fake account and phase (03-architecture.md 7.3). PHASE 2 from Q01 (14 3.3).
SYNTH_ACCOUNT ?= 111111111111
PHASE ?= 2
# Fake repository for the GitHub OIDC roles (feature oidc_ci, phase 2, Q17); a real one is -c only.
SYNTH_GITHUB_REPO ?= example-owner/rqa

.PHONY: help sync lint fmt typecheck test test-py39 test-pg contracts build-lambdas engine-smoke build-images synth policy lint-md check audit web web-local
LIFECYCLE := outputs env deploy pause resume down down-all leftovers user export restore export-full
.PHONY: $(LIFECYCLE)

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

typecheck: ## mypy --strict on common/rqa_common, infra/cdk/rqa_cdk, glue, kg, tools and agent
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
	  -o addopts="--strict-markers -ra" tests/unit kg/tests

test-pg: ## pg tests (migrations apply/rollback/apply, pg_local) on RQA_TEST_PG_DSN, coverage 80%
	@test -n "$${RQA_TEST_PG_DSN:-}" || { echo "test-pg: RQA_TEST_PG_DSN 필요 (docs/guide/make.md)"; exit 2; }
	$(UV) run pytest -m pg --cov --cov-config=tests/pg.coveragerc --cov-report=term

contracts: ## Schemas, examples and Pydantic models agree (tests/unit/contracts)
	$(UV) run pytest -q tests/unit/contracts tests/unit/common/test_schemas_read.py

build-lambdas: ## zip Lambda folders build/lambda/<name> (deps for arm64 + sources at repo paths)
	$(UV) run python scripts/build_lambdas.py

engine-smoke: ## kordoc from ingest/parse/package-lock.json on the local Node + one synthetic PDF
	cd ingest/parse && npm ci --omit=dev --omit=optional --ignore-scripts --no-audit --no-fund --silent
	KORDOC_CLI=$(CURDIR)/ingest/parse/node_modules/kordoc/dist/cli.js \
	  $(UV) run pytest -q -p no:cacheprovider tests/unit/parse/test_engine.py

build-images: ## arm64 container images, tag :local (people only; RIE smoke in docs/guide/make.md)
	docker buildx build --platform linux/arm64 --load -f ingest/parse/Dockerfile -t rqa-parse-lambda:local .
	docker buildx build --platform linux/arm64 --load -f web/api/Dockerfile -t rqa-web-api:local .
	docker buildx build --platform linux/arm64 --load -f ingest/collect/browser/Dockerfile -t rqa-collect-browser:local .

synth: build-lambdas ## cdk synth of every stack with a fake account (no AWS call), cdk-nag warn-only
	cd infra/cdk && npm ci --no-audit --no-fund --silent && npx cdk synth -q \
	  -c account=$(SYNTH_ACCOUNT) -c allowed_accounts=$(SYNTH_ACCOUNT) -c phase=$(PHASE) \
	  -c github_repo=$(SYNTH_GITHUB_REPO)
	@ls infra/cdk/cdk.out/*.template.json | sed 's|.*/|synth: |'

web: ## SPA: npm ci, contract types up to date, eslint+prettier, tsc, vitest (lines 80%), build + dist checks
	cd web/spa && npm ci --ignore-scripts --no-audit --no-fund --silent
	cd web/spa && npm run --silent types && git diff --exit-code -- src/types
	cd web/spa && npm run lint && npm run typecheck && npm test && npm run build

web-local: ## Local web API with fake login and fake Runtime on :8080 (vite dev server: cd web/spa && npm run dev)
	RQA_ENV=local RQA_AUTH_MODE=fake RQA_RUNTIME_PROFILE=fake \
	  $(UV) run uvicorn rqa_web.main:app --host 127.0.0.1 --port 8080

# --- deploy lifecycle: PEOPLE ONLY, from WSL after aws sso login + export CDK_CTX (13 6.1 · 6.2).
# Agents never run these (AGENTS.md 7 "AWS"). Each one checks the account against allowed_accounts.
outputs: ## (people) SSM /rqa/infra/* -> cdk-outputs.json
	bash scripts/ops.sh $@
env: ## (people) SSM /rqa/infra/* -> .env
	bash scripts/ops.sh $@
deploy: ## (people) synth, then stacks in order (STACKS="RqaData" for some), then outputs
	bash scripts/ops.sh $@
pause: ## (people) after work: stop Scheduler/web/SF, keep every stack
	bash scripts/ops.sh $@
resume: ## (people) web concurrency back (SCHEDULER=on turns the Scheduler on)
	bash scripts/ops.sh $@
down: ## (people) repair: delete Observability/Web/Ingest/Agent (FORCE=1 stops running SF)
	bash scripts/ops.sh $@
down-all: ## (people) long break: export, down, Data, Network, rqa/* secrets (SECURITY=1 too)
	bash scripts/ops.sh $@
leftovers: ## (people) list what is left after deletes (FIX=1 cleans)
	bash scripts/ops.sh $@
user: ## (people) first Cognito user from RQA_USER_EMAIL / RQA_USER_GROUP
	bash scripts/ops.sh $@
export: ## (people) S3 data, registry, Aurora -> RQA_EXPORT_DIR (default ~/rqa-export/<id>)
	bash scripts/ops.sh $@
restore: ## (people) RQA_EXPORT_DIR -> fresh deploy, then compare counts
	bash scripts/ops.sh $@
export-full: ## (people) Q18: Aurora CSV/JSONL + registry -> s3 export/<id>/ (30 days)
	bash scripts/ops.sh $@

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

# --- P08 evaluation (12-eval.md 4, 15-test-strategy.md 4.8). FAKE=1: no AWS or model call. -----
# A person's real run (WSL, H-37): drop FAKE, SOURCE=aurora; run_qa shows the call count and
# stops until YES=1. Outputs go to eval/out/ (git-ignored).
GOLD ?=
SOURCE ?= fixture
FIXTURE_DIR ?= tests/unit/fixtures/eval_source
SPLIT ?= all
FAKE ?=
YES ?=
CSV ?=
RUN ?=
.PHONY: check-gold eval-qa eval-dates eval-rerank golden eval-report eval-injection

check-gold: ## Golden quotes in the source text: passed / failed / stale (GOLD=, SOURCE=fixture|aurora)
	$(UV) run python tests/golden/check_gold.py --qa $(or $(GOLD),tests/golden/qa/qa_gold.jsonl) \
	  --source $(SOURCE) --fixture-dir $(FIXTURE_DIR)

eval-qa: ## Q&A evaluation -> eval/out/<run_id>.json (GOLD=, SPLIT=dev|test|all, FAKE=1, YES=1)
	$(UV) run python -m eval.run_qa --golden $(or $(GOLD),tests/golden/qa/qa_gold.jsonl) \
	  --split $(SPLIT) --fixture-dir $(FIXTURE_DIR) $(if $(FAKE),--fake --yes,) $(if $(YES),--yes,)

eval-rerank: ## Q11 r@5 before/after rerank + rerank_fallback ratio (GOLD=, SPLIT=, OUT=, FAKE=1 [FAIL_EVERY=N] or YES=1 for AWS)
	$(UV) run python -m eval.rerank_compare --golden $(or $(GOLD),tests/golden/qa/qa_gold.jsonl) \
	  --split $(SPLIT) $(if $(OUT),--out $(OUT),) $(if $(FAKE),--fake $(if $(FAIL_EVERY),--fail-every $(FAIL_EVERY),),--aws $(if $(YES),--yes,))

golden: ## Parse golden set (tests/golden/parse, synthetic, no AWS) = the parse-ci workflow (Q07)
	$(UV) run pytest -p no:cacheprovider tests/golden/parse

eval-report: ## Q16 full metric report over stored runs (RUNS="<run_id> [<run_id>]", GOLD=, INJ=, OUT=, MD=)
	$(UV) run python -m eval.report $(RUNS) --golden $(or $(GOLD),tests/golden/qa/qa_gold.jsonl) \
		$(if $(INJ),--injection $(INJ)) $(if $(OUT),--out $(OUT)) $(if $(MD),--md $(MD))

eval-injection: ## Q16 injection set through the provider + checks (fake; OUT=). promptfoo itself: H-47
	$(UV) run python -m eval.injection --fake $(if $(OUT),--out $(OUT))

eval-dates: ## Date golden vs results: row table (CSV= or RUN=<collect run_id>, GOLD=)
	$(UV) run python -m eval.run_dates --golden $(or $(GOLD),tests/golden/dates/dates_gold.csv) \
	  $(if $(CSV),--csv $(CSV),--run-id $(RUN))

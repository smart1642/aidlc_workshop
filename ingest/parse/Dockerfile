# syntax=docker/dockerfile:1
# rqa-parse-lambda (07-parse-ingest-kb.md 3, 03-architecture.md 3.3): Python 3.12 + Node 24.22.2 +
# kordoc, arm64. Build context = repo root (root .dockerignore keeps only the folders below).
# A person builds and smoke-tests it (`make build-images`, RIE, H-31); agents check it statically.
# Base images: tag + digest on the FROM lines (AGENTS.md 2.1), raised by Dependabot (docker).
# uv matches pyproject.toml required-version; Node matches .nvmrc.

FROM ghcr.io/astral-sh/uv:0.11.32@sha256:df4cae8f3a96d175e2e5f992e597550000edbe78fdc2594d5cd8de1a217f504c AS uv

# kordoc engine from package-lock.json: no dev / optional packages (OCR, rendering), no install
# scripts (AGENTS.md 2.1). The engine version must equal ingest/parse/package.json (+kordoc-{v}).
FROM --platform=linux/arm64 node:24.22.2-bookworm-slim@sha256:01d566e8d94d8c619591d78652babfccd3c6992a3dffa9ed5ab39e11cf6c70e9 AS engine
WORKDIR /opt/kordoc
COPY ingest/parse/package.json ingest/parse/package-lock.json ./
RUN npm ci --omit=dev --omit=optional --ignore-scripts --no-audit --no-fund \
 && npm cache clean --force \
 && node node_modules/kordoc/dist/cli.js --version

FROM --platform=linux/arm64 public.ecr.aws/lambda/python:3.12.2026.11.19.01-arm64@sha256:a787e192dd05575833d3e098c05f9ee72040e454aa37c6e9fc844fcd803d8a28
# Node needs libstdc++ on Amazon Linux 2023 (the Debian image links it dynamically).
RUN dnf install -y libstdc++ && dnf clean all && rm -rf /var/cache/dnf
COPY --from=engine /usr/local/bin/node /opt/node/bin/node
COPY --from=engine /opt/kordoc/node_modules /opt/kordoc/node_modules
RUN /opt/node/bin/node --version

# Python: the locked `parse` group + rqa_common's own dependencies (hashes from uv.lock), then the
# rqa_common member itself. uv is only used during the build.
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock /tmp/lock/
COPY infra/cdk/pyproject.toml /tmp/lock/infra/cdk/pyproject.toml
COPY common/ /tmp/lock/common/
RUN cd /tmp/lock \
 && uv export --frozen --no-default-groups --group parse --no-emit-workspace --no-header \
      -o /tmp/requirements.txt \
 && uv pip install --python /var/lang/bin/python3.12 --target "${LAMBDA_TASK_ROOT}" \
      --require-hashes --no-deps --only-binary :all: -r /tmp/requirements.txt \
 && uv pip install --python /var/lang/bin/python3.12 --target "${LAMBDA_TASK_ROOT}" --no-deps \
      /tmp/lock/common \
 && rm -rf /tmp/lock /tmp/requirements.txt /usr/local/bin/uv

# Sources at their repo paths; the bundle root is /var/task (D-102).
COPY config/ ${LAMBDA_TASK_ROOT}/config/
COPY contracts/ ${LAMBDA_TASK_ROOT}/contracts/
COPY ingest/__init__.py ${LAMBDA_TASK_ROOT}/ingest/__init__.py
COPY ingest/collect/ ${LAMBDA_TASK_ROOT}/ingest/collect/
COPY ingest/parse/ ${LAMBDA_TASK_ROOT}/ingest/parse/

ENV RQA_BUNDLE_ROOT=/var/task \
    KORDOC_NODE=/opt/node/bin/node \
    KORDOC_CLI=/opt/kordoc/node_modules/kordoc/dist/cli.js \
    KORDOC_OFFLINE=1

CMD ["ingest.parse.handler.handler"]

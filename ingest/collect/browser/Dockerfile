# syntax=docker/dockerfile:1
# rqa-collect-browser (06-collect-dates.md 14.3, Q03 · CL-13): Playwright Chromium + Korean fonts,
# arm64, Lambda container (role rqa-collect-lambda). Build context = repo root (root .dockerignore
# keeps only the folders copied below). cdk-assets builds it at deploy; a person builds it and
# checks one browser row per agency (`make build-images`, RIE, HANDOFF H-42). Agents only check it
# statically and never point it at a regulatory site.
# Base images: tag + digest on the FROM lines (AGENTS.md 2.1). The Playwright image is Ubuntu noble
# with Python 3.12 and the Chromium build of playwright 1.65.3 in /ms-playwright; the `browser`
# group pins the same playwright version (pyproject.toml), so the driver finds that build.
# The image is not a Lambda base image: awslambdaric is the runtime interface client.

FROM ghcr.io/astral-sh/uv:0.11.32@sha256:df4cae8f3a96d175e2e5f992e597550000edbe78fdc2594d5cd8de1a217f504c AS uv

FROM --platform=linux/arm64 mcr.microsoft.com/playwright/python:v1.65.3-noble-arm64@sha256:bdd953ace6470259804a5bfdb41b94dd6d3dbae95eb7652194918717d6d23b86

# Korean fonts: headless Chromium crashed on pages with Hangul without them (received 06 §14).
# Ubuntu noble packages (versions follow the image's apt snapshot at build time).
RUN apt-get update \
 && apt-get install -y --no-install-recommends fonts-noto-cjk fonts-nanum \
 && fc-cache -f \
 && rm -rf /var/lib/apt/lists/*

# Python: the locked `browser` group + rqa_common's own dependencies (hashes from uv.lock), then
# the rqa_common member itself, into /var/task. uv is only used during the build.
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock /tmp/lock/
COPY infra/cdk/pyproject.toml /tmp/lock/infra/cdk/pyproject.toml
COPY web/api/pyproject.toml /tmp/lock/web/api/pyproject.toml
COPY common/ /tmp/lock/common/
RUN cd /tmp/lock \
 && uv export --frozen --no-default-groups --group browser --no-emit-workspace --no-header \
      -o /tmp/requirements.txt \
 && uv pip install --python /usr/bin/python3 --target /var/task \
      --require-hashes --no-deps --only-binary :all: -r /tmp/requirements.txt \
 && uv pip install --python /usr/bin/python3 --target /var/task --no-deps /tmp/lock/common \
 && rm -rf /tmp/lock /tmp/requirements.txt /usr/local/bin/uv

# Sources at their repo paths; the bundle root is /var/task (D-102). No parse / glue code here.
COPY config/ /var/task/config/
COPY contracts/ /var/task/contracts/
COPY ingest/__init__.py /var/task/ingest/__init__.py
COPY ingest/collect/ /var/task/ingest/collect/

# Lambda gives a read-only file system except /tmp: Chromium's profile and caches go there.
ENV PYTHONPATH=/var/task \
    RQA_BUNDLE_ROOT=/var/task \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    HOME=/tmp \
    PYTHONUNBUFFERED=1
WORKDIR /var/task
ENTRYPOINT ["/usr/bin/python3", "-m", "awslambdaric"]
CMD ["ingest.collect.handlers.browser.handler"]

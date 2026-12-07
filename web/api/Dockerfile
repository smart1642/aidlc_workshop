# syntax=docker/dockerfile:1
# rqa-web-api (11-web.md 1 · 4.1 · 7, 13-infra-security-ops.md 3.6): FastAPI behind the Lambda
# Web Adapter (LWA), arm64, uvicorn on port 8080, Function URL RESPONSE_STREAM.
# Build context = repo root (root .dockerignore). cdk-assets builds it at deploy; a person builds
# and smoke-tests it locally (HANDOFF H-86). Base images: tag + digest (AGENTS.md 2.1). The
# Lambda base image is only the Python 3.12 arm64 OS layer (its entry point is replaced); LWA runs
# as an extension from /opt/extensions. No Node here (the SPA is built separately).

FROM ghcr.io/astral-sh/uv:0.11.32@sha256:df4cae8f3a96d175e2e5f992e597550000edbe78fdc2594d5cd8de1a217f504c AS uv
FROM public.ecr.aws/awsguru/aws-lambda-adapter:1.1.0-aarch64@sha256:98d6d1dc9ad3f18c6af7baaa397fb033a57d82f5bffb58ff33bef1c2e1f4f0fe AS lwa

FROM --platform=linux/arm64 public.ecr.aws/lambda/python:3.12.2026.11.19.01-arm64@sha256:a787e192dd05575833d3e098c05f9ee72040e454aa37c6e9fc844fcd803d8a28

COPY --from=lwa /lambda-adapter /opt/extensions/lambda-adapter

# Python: the locked dependencies of the member web/api (FastAPI, uvicorn, httpx, PyJWT,
# jsonschema, rqa_common's extras; hashes from uv.lock), then rqa_common itself.
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock /tmp/lock/
COPY infra/cdk/pyproject.toml /tmp/lock/infra/cdk/pyproject.toml
COPY web/api/pyproject.toml /tmp/lock/web/api/pyproject.toml
COPY common/ /tmp/lock/common/
RUN cd /tmp/lock \
 && uv export --frozen --no-default-groups --package rqa-web-api --no-emit-workspace --no-header \
      -o /tmp/requirements.txt \
 && uv pip install --python /var/lang/bin/python3.12 --target /opt/rqa \
      --require-hashes --no-deps --only-binary :all: -r /tmp/requirements.txt \
 && uv pip install --python /var/lang/bin/python3.12 --target /opt/rqa --no-deps /tmp/lock/common \
 && rm -rf /tmp/lock /tmp/requirements.txt /usr/local/bin/uv

# Sources at their repo paths (D-102): web/api + tools (impl) + kg + config + contracts.
COPY config/ /opt/rqa/config/
COPY contracts/ /opt/rqa/contracts/
COPY kg/ /opt/rqa/kg/
COPY tools/ /opt/rqa/tools/
COPY web/api/rqa_web/ /opt/rqa/rqa_web/

ARG RQA_GIT_SHA=unknown
ENV PYTHONPATH=/opt/rqa \
    RQA_BUNDLE_ROOT=/opt/rqa \
    RQA_GIT_SHA=${RQA_GIT_SHA} \
    PYTHONUNBUFFERED=1 \
    AWS_LWA_PORT=8080 \
    AWS_LWA_INVOKE_MODE=response_stream \
    AWS_LWA_READINESS_CHECK_PATH=/api/health
WORKDIR /opt/rqa
EXPOSE 8080
USER 1000
ENTRYPOINT ["/var/lang/bin/python3.12", "-m", "uvicorn", "rqa_web.main:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]

# syntax=docker/dockerfile:1
# rqa_qa_runtime (09-retrieval-agent.md 8.1, 13-infra-security-ops.md 3.4): the AgentCore Runtime
# container, arm64, HTTP on port 8080 (`/invocations`, `/ping` from bedrock-agentcore).
# Build context = repo root (root .dockerignore keeps only the folders below). cdk-assets builds
# it at deploy; a person builds and smoke-tests it locally (HANDOFF H-81). Agents check it
# statically. Base images: tag + digest (AGENTS.md 2.1), the same pins as ingest/parse/Dockerfile;
# the Lambda base image is used only as a Python 3.12 arm64 OS layer (its entry point is replaced).

FROM ghcr.io/astral-sh/uv:0.11.32@sha256:df4cae8f3a96d175e2e5f992e597550000edbe78fdc2594d5cd8de1a217f504c AS uv

FROM --platform=linux/arm64 public.ecr.aws/lambda/python:3.12.2026.11.19.01-arm64@sha256:a787e192dd05575833d3e098c05f9ee72040e454aa37c6e9fc844fcd803d8a28

# Python: the locked `agent` group + rqa_common's own dependencies (hashes from uv.lock), then the
# rqa_common member itself. uv is only used during the build.
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock /tmp/lock/
COPY infra/cdk/pyproject.toml /tmp/lock/infra/cdk/pyproject.toml
COPY common/ /tmp/lock/common/
RUN cd /tmp/lock \
 && uv export --frozen --no-default-groups --group agent --no-emit-workspace --no-header \
      -o /tmp/requirements.txt \
 && uv pip install --python /var/lang/bin/python3.12 --target /opt/rqa \
      --require-hashes --no-deps --only-binary :all: -r /tmp/requirements.txt \
 && uv pip install --python /var/lang/bin/python3.12 --target /opt/rqa --no-deps /tmp/lock/common \
 && rm -rf /tmp/lock /tmp/requirements.txt /usr/local/bin/uv

# Sources at their repo paths; the bundle root is /opt/rqa (D-102). glue/ is for the evidence
# cut (glue.curated_build); kg/ is the TBox + graph SQL the graph tools use; tools/ are the in-process tools of phase 1.
COPY config/ /opt/rqa/config/
COPY contracts/ /opt/rqa/contracts/
COPY glue/ /opt/rqa/glue/
COPY kg/ /opt/rqa/kg/
COPY tools/ /opt/rqa/tools/
COPY agent/ /opt/rqa/agent/

ENV PYTHONPATH=/opt/rqa \
    RQA_BUNDLE_ROOT=/opt/rqa \
    PYTHONUNBUFFERED=1
WORKDIR /opt/rqa
EXPOSE 8080
USER 1000
ENTRYPOINT ["/var/lang/bin/python3.12", "-m", "agent.app"]

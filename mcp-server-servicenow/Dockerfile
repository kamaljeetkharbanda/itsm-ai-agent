# syntax=docker/dockerfile:1.7
#
# Fleet Guardian ServiceNow MCP Server - Lambda container image.
#
# Same Lambda-compatibility constraints as Phase 1A.5:
#   - Image format MUST be Docker manifest V2 (not OCI)
#   - Use Lambda Web Adapter to run ASGI app on Lambda
#   - build_image.sh enforces --provenance=false --output=type=docker
#
# What this server does:
#   Wraps the community `mcp-server-servicenow` package (PyPI: mcp-server-servicenow).
#   That package ships 19 ServiceNow tools as a FastMCP server.
#   We instantiate it with Streamable HTTP transport and expose it on /mcp.

# ============================================================================
# Stage 1: builder - install dependencies into a clean prefix
# ============================================================================
FROM public.ecr.aws/lambda/python:3.13-arm64 AS builder

RUN dnf install -y gcc gcc-c++ make && dnf clean all

WORKDIR /build
COPY pyproject.toml ./

# Lambda Web Adapter v0.9.0 (same version as Phase 1A.5)
COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:0.9.0 /lambda-adapter /opt/extensions/lambda-adapter

# Install dependencies. Note: mcp-server-servicenow brings in fastmcp + httpx
# transitively, but we list them explicitly for version control.
RUN pip install --no-cache-dir --upgrade pip
RUN pip install --no-cache-dir --target /build/deps \
    "mcp-server-servicenow>=0.5.0,<0.6.0" \
    "fastmcp>=3.0.0,<4.0.0" \
    "mcp>=1.2.0" \
    "httpx>=0.27.0" \
    "pydantic>=2.7.0" \
    "pydantic-settings>=2.3.0" \
    "structlog>=24.1.0" \
    "aws-xray-sdk>=2.13.0" \
    "uvicorn>=0.30.0" \
    "starlette>=0.37.0"

# ============================================================================
# Stage 2: runtime
# ============================================================================
FROM public.ecr.aws/lambda/python:3.13-arm64

LABEL org.opencontainers.image.title="fleet-guardian-servicenow-mcp"
LABEL org.opencontainers.image.description="Lambda-hosted ServiceNow MCP wrapping community mcp-server-servicenow"
LABEL com.fleet-guardian.lambda-compatible="true"
LABEL com.fleet-guardian.required-build-flags="--provenance=false --output=type=docker"
LABEL com.fleet-guardian.upstream-package="mcp-server-servicenow>=0.5.0,<0.6.0"

COPY --from=builder /opt/extensions/lambda-adapter /opt/extensions/lambda-adapter

ENV AWS_LWA_PORT=8080
ENV AWS_LWA_READINESS_CHECK_PATH=/health
ENV AWS_LWA_INVOKE_MODE=buffered

COPY --from=builder /build/deps ${LAMBDA_TASK_ROOT}
COPY src/ ${LAMBDA_TASK_ROOT}/

# ENTRYPOINT bypasses Lambda's default Python handler dispatch (see Phase 1A.5).
# Lambda Web Adapter polls /health on port 8080 and forwards Lambda events as HTTP.
ENTRYPOINT ["python", "-m", "uvicorn", \
            "fleet_guardian_servicenow_mcp.lambda_handler:app", \
            "--host", "0.0.0.0", \
            "--port", "8080", \
            "--no-access-log"]

CMD []

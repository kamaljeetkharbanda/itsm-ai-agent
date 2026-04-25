# syntax=docker/dockerfile:1.7
#
# Fleet Guardian MCP Server - Lambda container image.
#
# IMPORTANT - Two Lambda compatibility constraints handled here:
#
# 1. Image format must be Docker manifest V2, not OCI:
#    Modern docker buildx defaults to OCI which Lambda REJECTS.
#    build_image.sh enforces --provenance=false --output=type=docker.
#
# 2. We use Lambda Web Adapter to run a regular ASGI app (Starlette + uvicorn)
#    on Lambda. The adapter:
#      a) Polls /health on port 8080 to know when our app is ready.
#      b) Forwards each Lambda invocation as an HTTP request to our app.
#
#    This means our container's main process must be the long-running uvicorn
#    server - NOT Lambda's default Python bootstrap. We override ENTRYPOINT
#    to bypass Lambda's default Python handler dispatch.

# ============================================================================
# Stage 1: builder - install dependencies into a clean prefix
# ============================================================================
FROM public.ecr.aws/lambda/python:3.13-arm64 AS builder

RUN dnf install -y gcc gcc-c++ make && dnf clean all

WORKDIR /build
COPY pyproject.toml ./

# Lambda Web Adapter binary copied from the official AWS-published image.
# Pinned to v0.9.0 for reproducibility.
COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:0.9.0 /lambda-adapter /opt/extensions/lambda-adapter

# Python deps installed into a prefix that the runtime stage copies wholesale.
RUN pip install --no-cache-dir --upgrade pip
RUN pip install --no-cache-dir --target /build/deps \
    "mcp>=1.2.0" \
    "httpx>=0.27.0" \
    "pydantic>=2.7.0" \
    "pydantic-settings>=2.3.0" \
    "structlog>=24.1.0" \
    "aws-xray-sdk>=2.13.0" \
    "boto3>=1.34.0" \
    "uvicorn>=0.30.0" \
    "starlette>=0.37.0"

# ============================================================================
# Stage 2: runtime - what Lambda actually runs
# ============================================================================
FROM public.ecr.aws/lambda/python:3.13-arm64

LABEL org.opencontainers.image.title="fleet-guardian-mcp-server"
LABEL org.opencontainers.image.description="Fleet Guardian MCP Server - Lambda Web Adapter + ASGI"
LABEL com.fleet-guardian.lambda-compatible="true"
LABEL com.fleet-guardian.required-build-flags="--provenance=false --output=type=docker"

# Lambda Web Adapter from builder stage. Lambda auto-loads any executable
# under /opt/extensions/ as a Lambda extension at container start.
COPY --from=builder /opt/extensions/lambda-adapter /opt/extensions/lambda-adapter

# Configure the adapter:
#   AWS_LWA_PORT - port our app listens on (uvicorn binds here)
#   AWS_LWA_READINESS_CHECK_PATH - adapter polls this path waiting for 200
#   AWS_LWA_INVOKE_MODE - "buffered" works for both Lambda Function URL and
#       API Gateway HTTP API. "response_stream" requires Function URL with
#       streaming response support, which we may add later for true MCP
#       streaming. Buffered is correct for our current API Gateway path.
ENV AWS_LWA_PORT=8080
ENV AWS_LWA_READINESS_CHECK_PATH=/health
ENV AWS_LWA_INVOKE_MODE=buffered

# Install dependencies and source code into the Python search path.
COPY --from=builder /build/deps ${LAMBDA_TASK_ROOT}
COPY src/ ${LAMBDA_TASK_ROOT}/

# CRITICAL: override Lambda's default ENTRYPOINT.
#
# The default Lambda Python image runs `/lambda-entrypoint.sh CMD` where
# CMD is treated as `module.function` and dispatched per invocation.
# That model is wrong for Lambda Web Adapter, which needs a long-running
# HTTP server.
#
# We replace ENTRYPOINT with a direct Python invocation that starts uvicorn,
# binding our Starlette ASGI app to 0.0.0.0:8080 indefinitely. The Lambda
# Web Adapter then forwards Lambda invocations to that local server.
ENTRYPOINT ["python", "-m", "uvicorn", \
            "fleet_guardian_mcp.lambda_handler:app", \
            "--host", "0.0.0.0", \
            "--port", "8080", \
            "--no-access-log"]

# CMD must be empty (or omitted). If we set CMD, Lambda's runtime will try
# to interpret it as a handler reference and fight with our ENTRYPOINT.
CMD []

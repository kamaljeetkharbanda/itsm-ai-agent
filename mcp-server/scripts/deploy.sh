#!/usr/bin/env bash
# Full deploy pipeline: tests -> build -> push -> terraform apply -> smoke test.
#
# Run this after any code change to ship the updated MCP server.
# Aborts on first failure - never deploys broken code.
#
# Usage:
#   bash scripts/deploy.sh            # full pipeline
#   bash scripts/deploy.sh --skip-tests  # for emergency hotfix only

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MCP_DIR="$(dirname "$SCRIPT_DIR")"
PROJECT_ROOT="$(cd "$MCP_DIR/.." && pwd)"
cd "$MCP_DIR"

SKIP_TESTS=false
if [ "${1:-}" = "--skip-tests" ]; then
  SKIP_TESTS=true
fi

echo "==========================================="
echo "Fleet Guardian MCP Server - Deploy"
echo "==========================================="
echo "Started: $(date)"
echo ""

# -----------------------------------------------------------------------------
# Stage 1: Unit tests
# -----------------------------------------------------------------------------
if [ "$SKIP_TESTS" = false ]; then
  echo ">>> Stage 1: Unit tests"
  if [ ! -d ".venv" ]; then
    echo "Creating venv..."
    python3 -m venv .venv
    .venv/bin/pip install --quiet --upgrade pip
    .venv/bin/pip install --quiet -e ".[dev]"
  fi
  .venv/bin/pytest tests/unit/ -q
  echo ""
else
  echo ">>> Stage 1: Unit tests SKIPPED (--skip-tests flag)"
  echo ""
fi

# -----------------------------------------------------------------------------
# Stage 2: Build container
# -----------------------------------------------------------------------------
echo ">>> Stage 2: Build container image"
bash "$SCRIPT_DIR/build_image.sh"
echo ""

# -----------------------------------------------------------------------------
# Stage 3: Push to ECR
# -----------------------------------------------------------------------------
echo ">>> Stage 3: Push to ECR"
bash "$SCRIPT_DIR/push_image.sh"
echo ""

# -----------------------------------------------------------------------------
# Stage 4: Terraform apply (uses image:latest tag - Lambda picks up new image)
# -----------------------------------------------------------------------------
echo ">>> Stage 4: Terraform apply"

# Pull Phase 1A outputs so we can wire in the upstream API URL/key
PHASE1A_API_URL=$(terraform -chdir="$PROJECT_ROOT/infra/aws" output -raw api_invoke_url)
PHASE1A_API_KEY=$(cat "$PROJECT_ROOT/.api_key")

cd "$MCP_DIR/infra"

# First-time init (idempotent)
if [ ! -d ".terraform" ]; then
  terraform init
fi

# Apply with current image tag
terraform apply -auto-approve \
  -var "phase1a_api_url=${PHASE1A_API_URL}" \
  -var "phase1a_api_key=${PHASE1A_API_KEY}"

# Force Lambda to pick up the new image (terraform doesn't know the image
# changed since image_tag is "latest")
LAMBDA_NAME=$(terraform output -raw lambda_function_name)
ECR_URL=$(terraform output -raw ecr_repository_url)
echo "Updating Lambda code to ${ECR_URL}:latest..."
aws lambda update-function-code \
  --function-name "$LAMBDA_NAME" \
  --image-uri "${ECR_URL}:latest" \
  --no-cli-pager > /dev/null

# Wait for Lambda to be ready
echo "Waiting for Lambda update..."
aws lambda wait function-updated --function-name "$LAMBDA_NAME"
echo "Lambda updated."
echo ""

# -----------------------------------------------------------------------------
# Stage 5: Smoke test
# -----------------------------------------------------------------------------
echo ">>> Stage 5: Smoke test"
cd "$MCP_DIR"
bash "$SCRIPT_DIR/smoke_test.sh"

echo ""
echo "==========================================="
echo "Deploy complete: $(date)"
echo "==========================================="
echo ""
echo "MCP endpoint:   $(terraform -chdir=infra output -raw mcp_endpoint_url)"
echo "Health URL:     $(terraform -chdir=infra output -raw health_endpoint_url)"
echo "Dashboard:      $(terraform -chdir=infra output -raw dashboard_url)"

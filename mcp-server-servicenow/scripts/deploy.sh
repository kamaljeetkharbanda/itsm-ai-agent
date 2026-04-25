#!/usr/bin/env bash
# Full deploy pipeline: tests -> build -> push -> terraform apply -> smoke test.
#
# Required env vars (passed to terraform):
#   SERVICENOW_INSTANCE_URL
#   SERVICENOW_USERNAME
#   SERVICENOW_PASSWORD
#
# Or set them in infra/terraform.tfvars.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MCP_DIR="$(dirname "$SCRIPT_DIR")"
cd "$MCP_DIR"

SKIP_TESTS=false
if [ "${1:-}" = "--skip-tests" ]; then
  SKIP_TESTS=true
fi

echo "==========================================="
echo "Fleet Guardian ServiceNow MCP - Deploy"
echo "==========================================="
echo "Started: $(date)"
echo ""

# Stage 1: Tests
if [ "$SKIP_TESTS" = false ]; then
  echo ">>> Stage 1: Unit tests"
  if [ ! -d ".venv" ]; then
    python3 -m venv .venv
    .venv/bin/pip install --quiet --upgrade pip
    .venv/bin/pip install --quiet -e ".[dev]"
  fi
  .venv/bin/pytest tests/unit/ -q
  echo ""
fi

# Stage 2: Build
echo ">>> Stage 2: Build container"
bash "$SCRIPT_DIR/build_image.sh"
echo ""

# Stage 3: Push
echo ">>> Stage 3: Push to ECR"
bash "$SCRIPT_DIR/push_image.sh"
echo ""

# Stage 4: Terraform apply
echo ">>> Stage 4: Terraform apply"

# Required env vars - terraform reads them via -var
: "${SERVICENOW_INSTANCE_URL:?SERVICENOW_INSTANCE_URL must be set}"
: "${SERVICENOW_USERNAME:?SERVICENOW_USERNAME must be set}"
: "${SERVICENOW_PASSWORD:?SERVICENOW_PASSWORD must be set}"

cd "$MCP_DIR/infra"

if [ ! -d ".terraform" ]; then
  terraform init
fi

terraform apply -auto-approve \
  -var "servicenow_instance_url=${SERVICENOW_INSTANCE_URL}" \
  -var "servicenow_username=${SERVICENOW_USERNAME}" \
  -var "servicenow_password=${SERVICENOW_PASSWORD}"

# Force Lambda to pull new image (terraform doesn't trigger on tag=latest)
LAMBDA_NAME=$(terraform output -raw lambda_function_name)
ECR_URL=$(terraform output -raw ecr_repository_url)
echo "Updating Lambda code to ${ECR_URL}:latest..."
aws lambda update-function-code \
  --function-name "$LAMBDA_NAME" \
  --image-uri "${ECR_URL}:latest" \
  --no-cli-pager > /dev/null

aws lambda wait function-updated --function-name "$LAMBDA_NAME"
echo "Lambda updated."
echo ""

# Stage 5: Smoke test
echo ">>> Stage 5: Smoke test"
cd "$MCP_DIR"
bash "$SCRIPT_DIR/smoke_test.sh"

echo ""
echo "==========================================="
echo "Deploy complete: $(date)"
echo "==========================================="
echo "MCP endpoint:   $(terraform -chdir=infra output -raw mcp_endpoint_url)"
echo "Health URL:     $(terraform -chdir=infra output -raw health_endpoint_url)"
echo "Dashboard:      $(terraform -chdir=infra output -raw dashboard_url)"

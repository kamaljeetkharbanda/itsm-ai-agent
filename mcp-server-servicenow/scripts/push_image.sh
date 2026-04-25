#!/usr/bin/env bash
# Push image to ECR. Validates ECR manifest is Lambda-compatible after push.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MCP_DIR="$(dirname "$SCRIPT_DIR")"

LOCAL_IMAGE="fleet-guardian-servicenow-mcp:latest"
AWS_REGION="${AWS_REGION:-us-east-1}"
REPO_NAME="fleet-guardian-servicenow-mcp"

echo "==========================================="
echo "Push ${REPO_NAME} to ECR"
echo "==========================================="

ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
ECR_REPO_URL=$(aws ecr describe-repositories \
  --repository-names "$REPO_NAME" \
  --query 'repositories[0].repositoryUri' \
  --output text 2>/dev/null || echo "")

if [ -z "$ECR_REPO_URL" ]; then
  echo "ERROR: ECR repository '$REPO_NAME' not found."
  echo "  Run 'terraform apply' first to create it."
  exit 1
fi

echo "Account:    $ACCOUNT_ID"
echo "Region:     $AWS_REGION"
echo "ECR repo:   $ECR_REPO_URL"
echo ""

if ! docker image inspect "$LOCAL_IMAGE" > /dev/null 2>&1; then
  echo "ERROR: Local image '$LOCAL_IMAGE' not found."
  echo "  Run 'bash scripts/build_image.sh' first."
  exit 1
fi

aws ecr get-login-password --region "$AWS_REGION" | \
  docker login --username AWS --password-stdin \
    "${ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"

if git rev-parse --short HEAD > /dev/null 2>&1; then
  GIT_SHA=$(git rev-parse --short HEAD)
else
  GIT_SHA="dev-$(date +%Y%m%d-%H%M%S)"
fi

docker tag "$LOCAL_IMAGE" "${ECR_REPO_URL}:latest"
docker tag "$LOCAL_IMAGE" "${ECR_REPO_URL}:${GIT_SHA}"

echo "Pushing latest..."
docker push "${ECR_REPO_URL}:latest"

echo "Pushing ${GIT_SHA}..."
docker push "${ECR_REPO_URL}:${GIT_SHA}"

# Validate ECR holds Lambda-compatible format
echo ""
echo "Validating ECR manifest format..."
MANIFEST=$(aws ecr batch-get-image \
  --repository-name "$REPO_NAME" \
  --image-ids imageTag=latest \
  --query 'images[0].imageManifest' \
  --output text)

MEDIA_TYPE=$(echo "$MANIFEST" | python3 -c "
import json, sys
print(json.load(sys.stdin).get('mediaType', 'unknown'))
")

echo "  ECR mediaType: $MEDIA_TYPE"

case "$MEDIA_TYPE" in
  "application/vnd.docker.distribution.manifest.v2+json")
    echo "  Status: OK - Lambda will accept this image"
    ;;
  *vnd.oci*)
    echo ""
    echo "ERROR: ECR holds OCI manifest. Lambda will reject this."
    echo "  Found:    $MEDIA_TYPE"
    echo "  Required: application/vnd.docker.distribution.manifest.v2+json"
    exit 1
    ;;
  *)
    echo "WARNING: Unknown mediaType. Proceed with caution."
    ;;
esac

echo ""
echo "Push complete."
echo "Image URI: ${ECR_REPO_URL}:${GIT_SHA}"

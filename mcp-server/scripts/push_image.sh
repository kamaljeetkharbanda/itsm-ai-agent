#!/usr/bin/env bash
# Push the local image to ECR.
#
# After push, this script validates the manifest format stored in ECR.
# If the manifest is OCI (which Lambda rejects), the script aborts and
# instructs you to rebuild. This catches:
#   - Images built with wrong flags
#   - Stale ECR images from prior misconfigured runs
#   - Race conditions where ECR re-encoded the manifest

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MCP_DIR="$(dirname "$SCRIPT_DIR")"

LOCAL_IMAGE="fleet-guardian-mcp-server:latest"
AWS_REGION="${AWS_REGION:-us-east-1}"
REPO_NAME="fleet-guardian-mcp-server"

echo "==========================================="
echo "Push image to ECR"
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

# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------
echo "Logging in to ECR..."
aws ecr get-login-password --region "$AWS_REGION" | \
  docker login --username AWS --password-stdin \
    "${ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"

# ---------------------------------------------------------------------------
# Tag and push
# ---------------------------------------------------------------------------
if git rev-parse --short HEAD > /dev/null 2>&1; then
  GIT_SHA=$(git rev-parse --short HEAD)
else
  GIT_SHA="dev-$(date +%Y%m%d-%H%M%S)"
fi

echo "Tagging..."
docker tag "$LOCAL_IMAGE" "${ECR_REPO_URL}:latest"
docker tag "$LOCAL_IMAGE" "${ECR_REPO_URL}:${GIT_SHA}"

echo "Pushing latest..."
docker push "${ECR_REPO_URL}:latest"

echo "Pushing ${GIT_SHA}..."
docker push "${ECR_REPO_URL}:${GIT_SHA}"

# ---------------------------------------------------------------------------
# Post-push validation: read the manifest BACK from ECR and verify format.
#
# This is the critical guardrail - even if local build was correct, we
# confirm what's actually in ECR is Lambda-compatible.
# ---------------------------------------------------------------------------
echo ""
echo "Validating ECR manifest format..."

MANIFEST=$(aws ecr batch-get-image \
  --repository-name "$REPO_NAME" \
  --image-ids imageTag=latest \
  --query 'images[0].imageManifest' \
  --output text)

# Extract the top-level mediaType. Should be:
#   application/vnd.docker.distribution.manifest.v2+json   <- OK for Lambda
#   application/vnd.oci.image.manifest.v1+json             <- BREAKS Lambda
#   application/vnd.oci.image.index.v1+json                <- BREAKS Lambda
MEDIA_TYPE=$(echo "$MANIFEST" | python3 -c "
import json, sys
m = json.load(sys.stdin)
print(m.get('mediaType', 'unknown'))
")

echo "  ECR manifest mediaType: $MEDIA_TYPE"

case "$MEDIA_TYPE" in
  "application/vnd.docker.distribution.manifest.v2+json")
    echo "  Status: OK - Lambda will accept this image"
    ;;
  *vnd.oci*)
    echo ""
    echo "ERROR: ECR holds an OCI-format manifest. Lambda will reject this."
    echo ""
    echo "  Found:    $MEDIA_TYPE"
    echo "  Required: application/vnd.docker.distribution.manifest.v2+json"
    echo ""
    echo "Possible causes:"
    echo "  1. Image was built with old or wrong flags. Re-run build_image.sh."
    echo "  2. Docker buildx version too old. Update Docker Desktop."
    echo "  3. BuildKit configuration overrides flags. Check ~/.docker/config.json"
    echo ""
    echo "To recover:"
    echo "  bash scripts/build_image.sh"
    echo "  bash scripts/push_image.sh"
    exit 1
    ;;
  *)
    echo ""
    echo "WARNING: Unknown manifest mediaType: $MEDIA_TYPE"
    echo "  Lambda compatibility cannot be verified. Proceed with caution."
    echo "  Expected: application/vnd.docker.distribution.manifest.v2+json"
    exit 1
    ;;
esac

echo ""
echo "Push complete."
echo ""
echo "Image URI for terraform: ${ECR_REPO_URL}:${GIT_SHA}"
echo ""
echo "Next: trigger Lambda update with:"
echo "  aws lambda update-function-code \\"
echo "    --function-name fleet-guardian-mcp-server \\"
echo "    --image-uri ${ECR_REPO_URL}:${GIT_SHA}"
echo "Or run: bash scripts/deploy.sh"

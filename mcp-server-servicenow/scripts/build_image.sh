#!/usr/bin/env bash
# Build the Fleet Guardian ServiceNow MCP server Docker image.
#
# Same Lambda-compatibility guards as Phase 1A.5:
#   --provenance=false : disable OCI attestation manifests
#   --output type=docker : force Docker manifest V2 format

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MCP_DIR="$(dirname "$SCRIPT_DIR")"
cd "$MCP_DIR"

IMAGE_NAME="fleet-guardian-servicenow-mcp"
EXTRA_TAG="${1:-}"

if git rev-parse --short HEAD > /dev/null 2>&1; then
  GIT_SHA=$(git rev-parse --short HEAD)
else
  GIT_SHA="dev"
fi

if ! docker buildx version > /dev/null 2>&1; then
  echo "ERROR: docker buildx not available."
  exit 1
fi

echo "==========================================="
echo "Build ${IMAGE_NAME}"
echo "==========================================="
echo "Git SHA:  $GIT_SHA"
echo "Platform: linux/arm64"
echo "Format:   Docker manifest V2 (Lambda-compatible)"
echo ""

docker buildx build \
  --platform linux/arm64 \
  --provenance=false \
  --output type=docker \
  --pull \
  --tag "${IMAGE_NAME}:latest" \
  --tag "${IMAGE_NAME}:${GIT_SHA}" \
  ${EXTRA_TAG:+--tag "${IMAGE_NAME}:${EXTRA_TAG}"} \
  .

# Validate manifest format
echo ""
echo "Validating manifest format..."
SAVED_MANIFEST=$(docker save "${IMAGE_NAME}:latest" | dd bs=4096 count=1 2>/dev/null \
  | strings | grep -E '"mediaType"' | head -3 || echo "")

if echo "$SAVED_MANIFEST" | grep -q "vnd.oci"; then
  echo "ERROR: Image was built in OCI format. Lambda will reject this."
  echo "Manifest: $SAVED_MANIFEST"
  exit 1
fi

echo "Manifest format: Docker V2 (verified)"
echo ""
echo "Build complete:"
docker images "${IMAGE_NAME}" --format "  {{.Repository}}:{{.Tag}}  ({{.Size}})"
echo ""
echo "Next: bash scripts/push_image.sh"

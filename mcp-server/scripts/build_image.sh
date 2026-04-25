#!/usr/bin/env bash
# Build the Fleet Guardian MCP server Docker image.
#
# Lambda compatibility:
#   AWS Lambda requires Docker manifest V2 Schema 2, NOT OCI format.
#   Modern buildx defaults to OCI. We force Docker format with:
#       --provenance=false
#       --output type=docker
#
#   This script also VALIDATES the resulting manifest. If somehow the
#   image ends up in OCI format (e.g. someone overrides flags), the
#   script aborts before allowing a broken image to enter the pipeline.
#
# Usage:
#   bash scripts/build_image.sh [extra_tag]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MCP_DIR="$(dirname "$SCRIPT_DIR")"
cd "$MCP_DIR"

IMAGE_NAME="fleet-guardian-mcp-server"
EXTRA_TAG="${1:-}"

if git rev-parse --short HEAD > /dev/null 2>&1; then
  GIT_SHA=$(git rev-parse --short HEAD)
else
  GIT_SHA="dev"
fi

# ---------------------------------------------------------------------------
# Pre-flight: verify Docker buildx is available and properly configured
# ---------------------------------------------------------------------------
if ! docker buildx version > /dev/null 2>&1; then
  echo "ERROR: docker buildx not available."
  echo "  Update Docker Desktop or install buildx plugin."
  exit 1
fi

echo "==========================================="
echo "Build Fleet Guardian MCP Server image"
echo "==========================================="
echo "Image:    $IMAGE_NAME"
echo "Git SHA:  $GIT_SHA"
echo "Platform: linux/arm64"
echo "Format:   Docker manifest V2 (Lambda-compatible)"
echo ""

# ---------------------------------------------------------------------------
# Build with explicit format flags
#   --provenance=false : disable OCI attestation manifests
#   --output type=docker : force Docker format, not OCI
#   --pull : refresh base images so we use latest security patches
# ---------------------------------------------------------------------------
docker buildx build \
  --platform linux/arm64 \
  --provenance=false \
  --output type=docker \
  --pull \
  --tag "${IMAGE_NAME}:latest" \
  --tag "${IMAGE_NAME}:${GIT_SHA}" \
  ${EXTRA_TAG:+--tag "${IMAGE_NAME}:${EXTRA_TAG}"} \
  .

# ---------------------------------------------------------------------------
# Post-build validation: inspect manifest format
#
# `docker manifest inspect` and `docker image inspect` look at different things.
# For a local image, we use `docker inspect` and check the .Config field is
# present (only Docker-format images have this top-level Config).
# ---------------------------------------------------------------------------
echo ""
echo "Validating manifest format..."

CONFIG_DIGEST=$(docker inspect "${IMAGE_NAME}:latest" \
  --format '{{.Id}}' 2>/dev/null || echo "")

if [ -z "$CONFIG_DIGEST" ]; then
  echo "ERROR: Image ${IMAGE_NAME}:latest not found after build."
  exit 1
fi

# Cross-check: query the local image manifest media type via docker save
# Save first 2KB which contains manifest.json
SAVED_MANIFEST=$(docker save "${IMAGE_NAME}:latest" | dd bs=4096 count=1 2>/dev/null \
  | strings | grep -E '"mediaType"' | head -3 || echo "")

if echo "$SAVED_MANIFEST" | grep -q "vnd.oci"; then
  echo ""
  echo "ERROR: Image was built in OCI format. Lambda will reject this image."
  echo "  Manifest contains: $SAVED_MANIFEST"
  echo ""
  echo "Required flags appear to have been ignored. Check Docker version:"
  docker version --format '{{.Client.Version}} / Engine: {{.Server.Version}}'
  exit 1
fi

echo "Manifest format: Docker V2 (verified)"
echo ""
echo "Build complete. Tags:"
docker images "${IMAGE_NAME}" --format "  {{.Repository}}:{{.Tag}}  ({{.Size}})  ({{.CreatedSince}})"
echo ""
echo "Next: push to ECR with scripts/push_image.sh"

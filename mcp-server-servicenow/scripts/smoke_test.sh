#!/usr/bin/env bash
# Post-deploy smoke tests for the ServiceNow MCP server.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MCP_DIR="$(dirname "$SCRIPT_DIR")"
cd "$MCP_DIR/infra"

API_BASE=$(terraform output -raw api_gateway_invoke_url)
MCP_URL="${API_BASE}/mcp"
HEALTH_URL="${API_BASE}/health"

echo "==========================================="
echo "ServiceNow MCP Server Smoke Tests"
echo "==========================================="
echo "Health URL: $HEALTH_URL"
echo "MCP URL:    $MCP_URL"
echo ""

PASS=0
FAIL=0

# Test 1: Health endpoint (public)
echo "Test 1: Health check (no auth)"
HTTP_STATUS=$(curl -s -o /tmp/sn_health.json -w "%{http_code}" "$HEALTH_URL")
if [ "$HTTP_STATUS" = "200" ]; then
  if grep -q "fleet-guardian-servicenow" /tmp/sn_health.json; then
    echo "  [PASS] /health returns 200 with service identity"
    PASS=$((PASS+1))
  else
    echo "  [FAIL] /health returned 200 but unexpected body:"
    cat /tmp/sn_health.json
    FAIL=$((FAIL+1))
  fi
else
  echo "  [FAIL] /health returned HTTP $HTTP_STATUS"
  FAIL=$((FAIL+1))
fi

# Test 2: MCP endpoint requires IAM auth
echo "Test 2: MCP endpoint enforces IAM auth"
HTTP_STATUS=$(curl -s -o /dev/null -w "%{http_code}" \
  -X POST "$MCP_URL" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}')
if [ "$HTTP_STATUS" = "401" ] || [ "$HTTP_STATUS" = "403" ]; then
  echo "  [PASS] /mcp without IAM auth returns $HTTP_STATUS"
  PASS=$((PASS+1))
else
  echo "  [FAIL] /mcp without auth returned $HTTP_STATUS (expected 401/403)"
  FAIL=$((FAIL+1))
fi

echo ""
echo "==========================================="
echo "Smoke test results: $PASS passed, $FAIL failed"
echo "==========================================="

# Note: full MCP protocol testing requires IAM-signed requests.
# Use MCP Inspector for that (see MANUAL_STEPS_PHASE_1B.md).

if [ $FAIL -eq 0 ]; then
  exit 0
else
  exit 1
fi

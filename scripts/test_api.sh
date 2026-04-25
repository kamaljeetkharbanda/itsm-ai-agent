#!/usr/bin/env bash
# Fleet Guardian Phase 1A - Integration test script
# Run this AFTER terraform apply and seed_devices.py have completed.
#
# Usage:
#   bash scripts/test_api.sh
#
# Requires:
#   - .api_key file in project root (created during deployment)
#   - terraform output works in infra/aws/

set -e

# Locate project root (script is in scripts/ subdir)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# Get API URL and key
cd "$PROJECT_ROOT/infra/aws"
API_URL=$(terraform output -raw api_invoke_url)
cd "$PROJECT_ROOT"

if [ ! -f .api_key ]; then
  echo "ERROR: .api_key file not found at $PROJECT_ROOT/.api_key"
  echo "Run: aws apigateway get-api-key --api-key \$(terraform -chdir=infra/aws output -raw api_key_id) --include-value --query 'value' --output text > .api_key"
  exit 1
fi
API_KEY=$(cat .api_key)

echo "==========================================="
echo "Fleet Guardian API Integration Tests"
echo "==========================================="
echo "API URL: $API_URL"
echo ""

PASS=0
FAIL=0

run_test() {
  local name="$1"
  local expected_status="$2"
  local actual_status="$3"
  local extra_check="$4"
  
  if [ "$actual_status" = "$expected_status" ] && [ "$extra_check" != "FAIL" ]; then
    echo "  [PASS] $name"
    PASS=$((PASS+1))
  else
    echo "  [FAIL] $name (expected $expected_status, got $actual_status)"
    FAIL=$((FAIL+1))
  fi
}

# Test 1: Health check
echo "Test 1: Health check"
STATUS=$(curl -s -o /tmp/fg_resp.json -w "%{http_code}" -H "x-api-key: $API_KEY" "$API_URL/health")
SERVICE=$(jq -r '.service // "MISSING"' /tmp/fg_resp.json)
[ "$SERVICE" = "fleet-guardian" ] && CHECK="OK" || CHECK="FAIL"
run_test "GET /health returns 200 with service=fleet-guardian" "200" "$STATUS" "$CHECK"

# Test 2: Single device lookup
echo "Test 2: Single device"
STATUS=$(curl -s -o /tmp/fg_resp.json -w "%{http_code}" -H "x-api-key: $API_KEY" "$API_URL/device/SN-00001/health")
SERIAL=$(jq -r '.serial_number // "MISSING"' /tmp/fg_resp.json)
[ "$SERIAL" = "SN-00001" ] && CHECK="OK" || CHECK="FAIL"
run_test "GET /device/SN-00001/health returns device" "200" "$STATUS" "$CHECK"

# Test 3: Non-existent device
echo "Test 3: Non-existent device"
STATUS=$(curl -s -o /tmp/fg_resp.json -w "%{http_code}" -H "x-api-key: $API_KEY" "$API_URL/device/SN-99999/health")
run_test "GET /device/SN-99999/health returns 404" "404" "$STATUS" "OK"

# Test 4: Degraded devices
echo "Test 4: Degraded devices"
STATUS=$(curl -s -o /tmp/fg_resp.json -w "%{http_code}" -H "x-api-key: $API_KEY" "$API_URL/devices/degraded?threshold=85")
COUNT=$(jq -r '.count // 0' /tmp/fg_resp.json)
[ "$COUNT" -gt 50 ] && CHECK="OK" || CHECK="FAIL"
run_test "GET /devices/degraded?threshold=85 returns 50+ devices" "200" "$STATUS" "$CHECK"

# Test 5: Repeat offender query
echo "Test 5: Repeat offender"
STATUS=$(curl -s -o /tmp/fg_resp.json -w "%{http_code}" -H "x-api-key: $API_KEY" "$API_URL/users/jordan.lee@corp.example/devices")
HISTORY_LEN=$(jq -r '.devices[0].replacement_history | length' /tmp/fg_resp.json 2>/dev/null || echo "0")
[ "$HISTORY_LEN" -ge 3 ] && CHECK="OK" || CHECK="FAIL"
run_test "GET /users/jordan.lee@corp.example/devices shows 3+ replacements" "200" "$STATUS" "$CHECK"

# Test 6: Bad batch query
echo "Test 6: Bad batch"
STATUS=$(curl -s -o /tmp/fg_resp.json -w "%{http_code}" -H "x-api-key: $API_KEY" "$API_URL/batches/BATCH-2024-Q3-DELL/devices")
COUNT=$(jq -r '.count // 0' /tmp/fg_resp.json)
[ "$COUNT" -ge 20 ] && CHECK="OK" || CHECK="FAIL"
run_test "GET /batches/BATCH-2024-Q3-DELL/devices returns 20+ devices" "200" "$STATUS" "$CHECK"

# Test 7: Office health report
echo "Test 7: Office health report"
STATUS=$(curl -s -o /tmp/fg_resp.json -w "%{http_code}" -H "x-api-key: $API_KEY" "$API_URL/offices/London/health")
DEVICE_COUNT=$(jq -r '.device_count // 0' /tmp/fg_resp.json)
[ "$DEVICE_COUNT" -gt 100 ] && CHECK="OK" || CHECK="FAIL"
run_test "GET /offices/London/health returns 100+ devices" "200" "$STATUS" "$CHECK"

# Test 8: Auth enforcement
echo "Test 8: Auth enforcement"
STATUS=$(curl -s -o /dev/null -w "%{http_code}" "$API_URL/health")
run_test "GET /health WITHOUT api key returns 403" "403" "$STATUS" "OK"

echo ""
echo "==========================================="
echo "Results: $PASS passed, $FAIL failed"
echo "==========================================="
[ $FAIL -eq 0 ] && exit 0 || exit 1

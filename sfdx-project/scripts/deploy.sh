#!/bin/bash
#
# Fleet Guardian — Salesforce deploy script
#
# Validates source, deploys metadata, and runs Apex tests in one pass.
# Designed to fail fast and clearly so you can fix issues before they
# break the agent.
#
# Usage:
#   ./deploy.sh                            # full deploy + tests
#   ./deploy.sh --validate-only            # check-only, no actual deploy
#   ./deploy.sh --skip-tests               # deploy without running tests
#
# Prerequisites:
#   - SFDX CLI installed (sf --version → 2.x or higher)
#   - Authenticated to target org: sf org login web --alias fleet-guardian-dev
#   - Run from sfdx-project root (where sfdx-project.json lives)

set -e

TARGET_ORG="fleet-guardian-dev"
SOURCE_DIR="force-app"
TEST_LEVEL="RunLocalTests"   # Run only org-local tests (not packaged ones)

VALIDATE_ONLY=false
SKIP_TESTS=false

for arg in "$@"; do
    case $arg in
        --validate-only)
            VALIDATE_ONLY=true
            ;;
        --skip-tests)
            SKIP_TESTS=true
            ;;
        *)
            echo "Unknown argument: $arg"
            echo "Usage: ./deploy.sh [--validate-only] [--skip-tests]"
            exit 1
            ;;
    esac
done

# ---- Sanity checks ----
echo "==> Sanity checks..."

if [ ! -f "sfdx-project.json" ]; then
    echo "    ERROR: Not in sfdx-project root. cd to the directory containing sfdx-project.json"
    exit 1
fi

if ! command -v sf &> /dev/null; then
    echo "    ERROR: SFDX CLI not installed."
    echo "    Install: npm install -g @salesforce/cli"
    exit 1
fi

echo "    SFDX version: $(sf --version | head -1)"

# Verify auth
if ! sf org display --target-org "${TARGET_ORG}" &> /dev/null; then
    echo "    ERROR: Not authenticated to ${TARGET_ORG}"
    echo "    Run: sf org login web --alias ${TARGET_ORG}"
    exit 1
fi

ORG_USERNAME=$(sf org display --target-org "${TARGET_ORG}" --json | jq -r '.result.username' 2>/dev/null || echo "(jq not installed)")
ORG_INSTANCE=$(sf org display --target-org "${TARGET_ORG}" --json | jq -r '.result.instanceUrl' 2>/dev/null || echo "(jq not installed)")

echo "    Target org:   ${TARGET_ORG}"
echo "    Username:     ${ORG_USERNAME}"
echo "    Instance URL: ${ORG_INSTANCE}"
echo ""

# ---- Step 1: Validate ----
echo "==> Step 1: Validate source (deploy --dry-run)..."

if [ "$VALIDATE_ONLY" = true ]; then
    echo "    Mode: validate-only (no deploy)"
    sf project deploy validate \
        --source-dir "${SOURCE_DIR}" \
        --target-org "${TARGET_ORG}" \
        --test-level "${TEST_LEVEL}" \
        --wait 30
    echo ""
    echo "==> Validation complete. No deploy performed."
    exit 0
fi

# Quick metadata-only validation before real deploy
sf project deploy validate \
    --source-dir "${SOURCE_DIR}" \
    --target-org "${TARGET_ORG}" \
    --test-level NoTestRun \
    --wait 10 || {
        echo "    ERROR: Validation failed. Fix metadata errors before deploying."
        exit 1
    }

echo "    Validation OK."
echo ""

# ---- Step 2: Deploy ----
echo "==> Step 2: Deploying source to ${TARGET_ORG}..."

if [ "$SKIP_TESTS" = true ]; then
    echo "    Mode: deploy without running tests"
    sf project deploy start \
        --source-dir "${SOURCE_DIR}" \
        --target-org "${TARGET_ORG}" \
        --test-level NoTestRun \
        --wait 30
else
    sf project deploy start \
        --source-dir "${SOURCE_DIR}" \
        --target-org "${TARGET_ORG}" \
        --test-level "${TEST_LEVEL}" \
        --wait 30
fi

echo ""
echo "    Deploy complete."
echo ""

# ---- Step 3: Run tests with code coverage report ----
if [ "$SKIP_TESTS" = false ]; then
    echo "==> Step 3: Running tests with coverage..."

    sf apex run test \
        --target-org "${TARGET_ORG}" \
        --test-level "${TEST_LEVEL}" \
        --code-coverage \
        --wait 10 \
        --result-format human

    echo ""
fi

# ---- Step 4: Summary ----
echo "==> Deploy summary"
echo ""
echo "    Deployed classes:"
sf data query \
    --target-org "${TARGET_ORG}" \
    --query "SELECT Name, Status FROM ApexClass WHERE Name LIKE 'FleetGuardian%' OR Name LIKE 'Mcp%' ORDER BY Name" \
    --result-format human 2>/dev/null || echo "    (could not query class status)"

echo ""
echo "==> Next steps:"
echo "  1. Configure Named Credentials (UI):"
echo "       Setup → Named Credentials → see docs/manual_setup_named_credentials.md"
echo ""
echo "  2. Assign Permission Set to agent user:"
echo "       Setup → Permission Sets → Fleet Guardian Agent Access → Manage Assignments"
echo ""
echo "  3. Open Agentforce Builder:"
echo "       Verify red error indicators on subagents have cleared"
echo "       See docs/manual_wire_actions_to_subagents.md"
echo ""
echo "  4. Test in Conversation Preview:"
echo "       Try: 'My laptop is overheating, email is jordan.lee@acme.com'"
echo ""
echo "==> Done."

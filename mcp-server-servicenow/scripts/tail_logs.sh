#!/usr/bin/env bash
# Tail the ServiceNow MCP Lambda's CloudWatch logs.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MCP_DIR="$(dirname "$SCRIPT_DIR")"
cd "$MCP_DIR/infra"

LOG_GROUP=$(terraform output -raw log_group_lambda)
SINCE="${1:-1m}"
FOLLOW_FLAG="--follow"
if [ "${2:-}" = "--no-follow" ]; then
  FOLLOW_FLAG=""
fi

echo "Tailing $LOG_GROUP since $SINCE..."
echo "Press Ctrl+C to stop."
echo ""

aws logs tail "$LOG_GROUP" \
  --since "$SINCE" \
  --format short \
  $FOLLOW_FLAG

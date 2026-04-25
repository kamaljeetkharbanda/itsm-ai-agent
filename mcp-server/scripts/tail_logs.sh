#!/usr/bin/env bash
# Tail the MCP Lambda's CloudWatch logs in real time.
#
# Usage:
#   bash scripts/tail_logs.sh           # follow live
#   bash scripts/tail_logs.sh 30m       # logs from last 30 minutes
#   bash scripts/tail_logs.sh 1h --no-follow  # last hour, exit when done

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

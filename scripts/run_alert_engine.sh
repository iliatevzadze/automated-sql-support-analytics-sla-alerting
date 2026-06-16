#!/usr/bin/env bash

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="$PROJECT_DIR/logs"
LOG_FILE="$LOG_DIR/alert_engine.log"

mkdir -p "$LOG_DIR"

cd "$PROJECT_DIR"

{
  echo "================================================================"
  echo "Alert engine run started at: $(date --iso-8601=seconds)"
  echo "Project directory: $PROJECT_DIR"

  source "$PROJECT_DIR/.venv/bin/activate"

  python "$PROJECT_DIR/scripts/alert_engine.py" --send "$@"

  echo "Alert engine run completed at: $(date --iso-8601=seconds)"
} 2>&1 | tee -a "$LOG_FILE"

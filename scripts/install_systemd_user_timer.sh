#!/usr/bin/env bash

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SYSTEMD_USER_DIR="$HOME/.config/systemd/user"
SERVICE_TEMPLATE="$PROJECT_DIR/systemd/user/support-sla-alert.service.template"
TIMER_TEMPLATE="$PROJECT_DIR/systemd/user/support-sla-alert.timer"
SERVICE_TARGET="$SYSTEMD_USER_DIR/support-sla-alert.service"
TIMER_TARGET="$SYSTEMD_USER_DIR/support-sla-alert.timer"
MAX_ROWS="${1:-3}"

if [[ ! -f "$SERVICE_TEMPLATE" ]]; then
  echo "Missing service template: $SERVICE_TEMPLATE" >&2
  exit 1
fi

if [[ ! -f "$TIMER_TEMPLATE" ]]; then
  echo "Missing timer template: $TIMER_TEMPLATE" >&2
  exit 1
fi

mkdir -p "$SYSTEMD_USER_DIR"

sed \
  -e "s|__PROJECT_DIR__|$PROJECT_DIR|g" \
  -e "s|__MAX_ROWS__|$MAX_ROWS|g" \
  "$SERVICE_TEMPLATE" > "$SERVICE_TARGET"

cp "$TIMER_TEMPLATE" "$TIMER_TARGET"

systemctl --user daemon-reload

echo "Installed user Systemd files:"
echo "- $SERVICE_TARGET"
echo "- $TIMER_TARGET"
echo
echo "To test once:"
echo "  systemctl --user start support-sla-alert.service"
echo
echo "To enable timer:"
echo "  systemctl --user enable --now support-sla-alert.timer"
echo
echo "To disable timer:"
echo "  systemctl --user disable --now support-sla-alert.timer"

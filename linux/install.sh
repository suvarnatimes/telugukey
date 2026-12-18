#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
  cat <<EOF
Telugu Dual Keyboard — Universal Linux Installer
Usage:
  ./linux/install.sh [--app | --ibus | --all]

Options:
  --app    Install Standalone Desktop Pad for current user (no root required)
  --ibus   Install System-Wide IBus Input Source (requires sudo)
  --all    Install both Standalone Pad (current user) and IBus Engine (sudo)
EOF
}

MODE="${1:---all}"

case "$MODE" in
  --app)
    "$SCRIPT_DIR/install_linux_app.sh"
    ;;
  --ibus)
    if [ "${EUID:-$(id -u)}" -ne 0 ]; then
      sudo "$SCRIPT_DIR/ibus-telugu-dual/install_linux_ibus.sh"
    else
      "$SCRIPT_DIR/ibus-telugu-dual/install_linux_ibus.sh"
    fi
    ;;
  --all)
    "$SCRIPT_DIR/install_linux_app.sh"
    if [ "${EUID:-$(id -u)}" -eq 0 ]; then
      "$SCRIPT_DIR/ibus-telugu-dual/install_linux_ibus.sh"
    elif command -v ibus >/dev/null 2>&1; then
      echo ""
      echo "Installing system-wide IBus engine (requires sudo)..."
      sudo "$SCRIPT_DIR/ibus-telugu-dual/install_linux_ibus.sh"
    else
      echo "Note: ibus CLI not found; skipping IBus engine. Standalone app installed."
    fi
    ;;
  -h|--help)
    usage
    ;;
  *)
    usage
    exit 1
    ;;
esac

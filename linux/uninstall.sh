#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

"$SCRIPT_DIR/uninstall_linux_app.sh" || true

if [ -f /usr/share/ibus/component/telugu_dual.xml ] || [ -d /usr/local/share/ibus-telugu-dual ]; then
  if [ "${EUID:-$(id -u)}" -eq 0 ]; then
    "$SCRIPT_DIR/ibus-telugu-dual/uninstall_linux_ibus.sh"
  else
    sudo "$SCRIPT_DIR/ibus-telugu-dual/uninstall_linux_ibus.sh"
  fi
fi

echo "Telugu Dual Keyboard uninstalled."

#!/usr/bin/env bash
set -euo pipefail

if [ "${EUID:-$(id -u)}" -ne 0 ]; then
  echo "Please run with sudo: sudo $0"
  exit 1
fi

rm -rf /usr/local/share/ibus-telugu-dual /usr/share/ibus-telugu-dual
rm -rf /usr/local/share/ibus-telugukey /usr/share/ibus-telugukey
rm -f /usr/share/ibus/component/telugu_dual.xml
rm -f /usr/local/share/icons/hicolor/*/apps/telugu-dual-keyboard.png

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t /usr/local/share/icons/hicolor >/dev/null 2>&1 || true
fi

if command -v ibus >/dev/null 2>&1 && [ -n "${SUDO_USER:-}" ]; then
  su - "$SUDO_USER" -c "ibus restart" >/dev/null 2>&1 || true
fi

echo "Uninstalled Telugu Dual IBus Engine."

#!/usr/bin/env bash
set -euo pipefail

rm -rf "$HOME/.local/share/telugu-dual-keyboard"
rm -f "$HOME/.local/bin/telugu-dual-keyboard"
rm -f "$HOME/.local/share/applications/telugu-dual-keyboard.desktop"
rm -f "$HOME/.local/share/icons/hicolor/"*/apps/telugu-dual-keyboard.png

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
fi

echo "Uninstalled Telugu Dual Keyboard standalone app."

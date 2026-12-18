#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
TARGET_DIR="/usr/local/share/ibus-telugu-dual"
IBUS_COMP_DIR="/usr/share/ibus/component"
ICON_DIR="/usr/local/share/icons/hicolor"

echo "Installing Telugu Dual IBus Engine..."
if [ "${EUID:-$(id -u)}" -ne 0 ]; then
  echo "Please run with sudo: sudo $0"
  exit 1
fi

mkdir -p "$TARGET_DIR/core"
cp -r "$ROOT_DIR/core/"* "$TARGET_DIR/core/"
cp "$SCRIPT_DIR/engine.py" "$TARGET_DIR/engine.py"
chmod +x "$TARGET_DIR/engine.py"

for size in 48 64 128 256; do
  if [ -f "$ROOT_DIR/assets/icons/icon-${size}.png" ]; then
    mkdir -p "$ICON_DIR/${size}x${size}/apps"
    cp "$ROOT_DIR/assets/icons/icon-${size}.png" "$ICON_DIR/${size}x${size}/apps/telugu-dual-keyboard.png"
  fi
done
if [ -f "$ROOT_DIR/assets/icons/logo.png" ]; then
  mkdir -p "$ICON_DIR/512x512/apps"
  cp "$ROOT_DIR/assets/icons/logo.png" "$ICON_DIR/512x512/apps/telugu-dual-keyboard.png"
fi

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "$ICON_DIR" >/dev/null 2>&1 || true
fi

mkdir -p "$IBUS_COMP_DIR"
sed \
  -e "s|/usr/share/ibus-telugu-dual/engine.py|$TARGET_DIR/engine.py|g" \
  -e "s|/usr/share/icons/hicolor/128x128/apps/telugu-dual-keyboard.png|$ICON_DIR/128x128/apps/telugu-dual-keyboard.png|g" \
  "$SCRIPT_DIR/telugu_dual.xml" > "$IBUS_COMP_DIR/telugu_dual.xml"

echo "Restarting IBus..."
if command -v ibus >/dev/null 2>&1; then
  if [ -n "${SUDO_USER:-}" ]; then
    su - "$SUDO_USER" -c "ibus restart" >/dev/null 2>&1 || true
  else
    ibus restart >/dev/null 2>&1 || true
  fi
fi

echo "Done! Open Settings -> Keyboard -> Input Sources -> Add '+' -> Telugu -> Telugu Dual (Tanglish + Direct)."

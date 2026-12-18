#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
APP_DIR="$HOME/.local/share/telugu-dual-keyboard"
BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="$HOME/.local/share/applications"
ICON_BASE="$HOME/.local/share/icons/hicolor"

mkdir -p "$APP_DIR/core" "$APP_DIR/linux" "$BIN_DIR" "$DESKTOP_DIR"
cp -r "$ROOT_DIR/core/"* "$APP_DIR/core/"
cp "$SCRIPT_DIR/telugu_keyboard_linux.py" "$APP_DIR/linux/telugu_keyboard_linux.py"
chmod +x "$APP_DIR/linux/telugu_keyboard_linux.py"

for size in 48 64 128 256; do
  if [ -f "$ROOT_DIR/assets/icons/icon-${size}.png" ]; then
    mkdir -p "$ICON_BASE/${size}x${size}/apps"
    cp "$ROOT_DIR/assets/icons/icon-${size}.png" "$ICON_BASE/${size}x${size}/apps/telugu-dual-keyboard.png"
  fi
done
if [ -f "$ROOT_DIR/assets/icons/logo.png" ]; then
  mkdir -p "$ICON_BASE/512x512/apps"
  cp "$ROOT_DIR/assets/icons/logo.png" "$ICON_BASE/512x512/apps/telugu-dual-keyboard.png"
fi

cat > "$BIN_DIR/telugu-dual-keyboard" <<EOF
#!/usr/bin/env bash
exec python3 "$APP_DIR/linux/telugu_keyboard_linux.py" "\$@"
EOF
chmod +x "$BIN_DIR/telugu-dual-keyboard"

cat > "$DESKTOP_DIR/telugu-dual-keyboard.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Telugu Dual Keyboard
GenericName=Telugu Phonetic & InScript Pad
Comment=Tanglish phonetic, Direct Telugu InScript, and English Skip
Exec=$BIN_DIR/telugu-dual-keyboard
Icon=telugu-dual-keyboard
StartupWMClass=telugu-dual-keyboard
Terminal=false
Categories=Utility;Office;
Keywords=telugu;keyboard;tanglish;inscript;ime;
EOF

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "$ICON_BASE" >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
fi

echo "Installed! Launch 'Telugu Dual Keyboard' from your app menu or run: telugu-dual-keyboard"

#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
VERSION="${1:-$(python3 -c 'import sys; sys.path.insert(0, "'"$ROOT_DIR"'"); from core import __version__; print(__version__)')}"
PKG_NAME="telugu-dual-keyboard_${VERSION}_all"
BUILD_ROOT="$(mktemp -d)"
STAGE="$BUILD_ROOT/$PKG_NAME"
OUT_DIR="$ROOT_DIR/dist"

trap 'rm -rf "$BUILD_ROOT"' EXIT

mkdir -p "$OUT_DIR"
mkdir -p \
  "$STAGE/DEBIAN" \
  "$STAGE/usr/bin" \
  "$STAGE/usr/share/applications" \
  "$STAGE/usr/share/ibus/component" \
  "$STAGE/usr/share/ibus-telugu-dual/core" \
  "$STAGE/usr/share/telugu-dual-keyboard/core" \
  "$STAGE/usr/share/telugu-dual-keyboard/linux" \
  "$STAGE/usr/share/doc/telugu-dual-keyboard"
chmod 755 "$STAGE/DEBIAN"

# 1. Core + IBus Engine
cp -r "$ROOT_DIR/core/"* "$STAGE/usr/share/ibus-telugu-dual/core/"
cp "$SCRIPT_DIR/ibus-telugu-dual/engine.py" "$STAGE/usr/share/ibus-telugu-dual/engine.py"
chmod 755 "$STAGE/usr/share/ibus-telugu-dual/engine.py"
cp "$SCRIPT_DIR/ibus-telugu-dual/telugu_dual.xml" "$STAGE/usr/share/ibus/component/telugu_dual.xml"
chmod 644 "$STAGE/usr/share/ibus/component/telugu_dual.xml"

# 2. Standalone Pad + launcher
cp -r "$ROOT_DIR/core/"* "$STAGE/usr/share/telugu-dual-keyboard/core/"
cp "$SCRIPT_DIR/telugu_keyboard_linux.py" "$STAGE/usr/share/telugu-dual-keyboard/linux/telugu_keyboard_linux.py"
chmod 755 "$STAGE/usr/share/telugu-dual-keyboard/linux/telugu_keyboard_linux.py"

cat > "$STAGE/usr/bin/telugu-dual-keyboard" <<'EOF'
#!/usr/bin/env bash
exec python3 /usr/share/telugu-dual-keyboard/linux/telugu_keyboard_linux.py "$@"
EOF
chmod 755 "$STAGE/usr/bin/telugu-dual-keyboard"

# 3. Desktop Entry & Icons
cat > "$STAGE/usr/share/applications/telugu-dual-keyboard.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Telugu Dual Keyboard
GenericName=Telugu Phonetic & InScript Pad
Comment=Tanglish phonetic, Direct Telugu InScript, and English Skip
Exec=/usr/bin/telugu-dual-keyboard
Icon=telugu-dual-keyboard
StartupWMClass=telugu-dual-keyboard
Terminal=false
Categories=Utility;Office;
Keywords=telugu;keyboard;tanglish;inscript;ime;
EOF
chmod 644 "$STAGE/usr/share/applications/telugu-dual-keyboard.desktop"

for size in 48 64 128 256; do
  if [ -f "$ROOT_DIR/assets/icons/icon-${size}.png" ]; then
    mkdir -p "$STAGE/usr/share/icons/hicolor/${size}x${size}/apps"
    cp "$ROOT_DIR/assets/icons/icon-${size}.png" "$STAGE/usr/share/icons/hicolor/${size}x${size}/apps/telugu-dual-keyboard.png"
    chmod 644 "$STAGE/usr/share/icons/hicolor/${size}x${size}/apps/telugu-dual-keyboard.png"
  fi
done
if [ -f "$ROOT_DIR/assets/icons/logo.png" ]; then
  mkdir -p "$STAGE/usr/share/icons/hicolor/512x512/apps"
  cp "$ROOT_DIR/assets/icons/logo.png" "$STAGE/usr/share/icons/hicolor/512x512/apps/telugu-dual-keyboard.png"
  chmod 644 "$STAGE/usr/share/icons/hicolor/512x512/apps/telugu-dual-keyboard.png"
fi

# 4. Strip __pycache__ and copy docs/license
find "$STAGE" -type d -name "__pycache__" -exec rm -rf {} +
if [ -f "$ROOT_DIR/LICENSE" ]; then
  cp "$ROOT_DIR/LICENSE" "$STAGE/usr/share/doc/telugu-dual-keyboard/copyright"
  chmod 644 "$STAGE/usr/share/doc/telugu-dual-keyboard/copyright"
fi

# 5. DEBIAN metadata & hooks
cat > "$STAGE/DEBIAN/control" <<EOF
Package: telugu-dual-keyboard
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: all
Maintainer: suvarnatimes <https://github.com/suvarnatimes/telugukey>
Homepage: https://github.com/suvarnatimes/telugukey
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-3.0, gir1.2-ibus-1.0, ibus
Recommends: python3-tk
Description: Dual-mode Telugu keyboard (Tanglish phonetic, Direct InScript, Skip)
 Telugu Dual Keyboard provides both a native system-wide IBus input engine
 and a standalone desktop pad supporting Tanglish phonetic transliteration,
 Direct Telugu InScript layout, CapsLock English skip, and inline \\word escape.
EOF

cat > "$STAGE/DEBIAN/postinst" <<'EOF'
#!/usr/bin/env bash
set -e

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
fi

if command -v ibus >/dev/null 2>&1; then
  for uid_dir in /run/user/*; do
    [ -S "$uid_dir/bus" ] || continue
    uid="$(basename "$uid_dir")"
    user_name="$(id -nu "$uid" 2>/dev/null || true)"
    [ -n "$user_name" ] || continue
    if pgrep -u "$uid" -x ibus-daemon >/dev/null 2>&1; then
      su - "$user_name" -c "DBUS_SESSION_BUS_ADDRESS=unix:path=$uid_dir/bus DISPLAY=:0 ibus restart" >/dev/null 2>&1 || true
    fi
  done
fi

exit 0
EOF
chmod 755 "$STAGE/DEBIAN/postinst"

cat > "$STAGE/DEBIAN/postrm" <<'EOF'
#!/usr/bin/env bash
set -e

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
fi
if command -v ibus >/dev/null 2>&1; then
  for uid_dir in /run/user/*; do
    [ -S "$uid_dir/bus" ] || continue
    uid="$(basename "$uid_dir")"
    user_name="$(id -nu "$uid" 2>/dev/null || true)"
    [ -n "$user_name" ] || continue
    if pgrep -u "$uid" -x ibus-daemon >/dev/null 2>&1; then
      su - "$user_name" -c "DBUS_SESSION_BUS_ADDRESS=unix:path=$uid_dir/bus DISPLAY=:0 ibus restart" >/dev/null 2>&1 || true
    fi
  done
fi

exit 0
EOF
chmod 755 "$STAGE/DEBIAN/postrm"

dpkg-deb --build --root-owner-group "$STAGE" "$OUT_DIR/${PKG_NAME}.deb"
echo "Built Debian package: $OUT_DIR/${PKG_NAME}.deb"

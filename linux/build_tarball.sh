#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
OUT_DIR="$ROOT_DIR/dist"
STAGE_NAME="telugu-dual-keyboard-linux"
BUILD_ROOT="$(mktemp -d)"
STAGE="$BUILD_ROOT/$STAGE_NAME"

trap 'rm -rf "$BUILD_ROOT"' EXIT

mkdir -p "$OUT_DIR" "$STAGE"
cp -r "$ROOT_DIR/core" "$STAGE/"
cp -r "$ROOT_DIR/linux" "$STAGE/"
if [ -d "$ROOT_DIR/assets" ]; then
  cp -r "$ROOT_DIR/assets" "$STAGE/"
fi
if [ -d "$ROOT_DIR/docs" ]; then
  cp -r "$ROOT_DIR/docs" "$STAGE/"
fi
for f in LICENSE README.md; do
  if [ -f "$ROOT_DIR/$f" ]; then
    cp "$ROOT_DIR/$f" "$STAGE/"
  fi
done

find "$STAGE" -type d -name "__pycache__" -exec rm -rf {} +
find "$STAGE/linux" -type f -name "*.sh" -exec chmod +x {} +
chmod +x "$STAGE/linux/telugu_keyboard_linux.py" "$STAGE/linux/ibus-telugu-dual/engine.py"

tar -czf "$OUT_DIR/TeluguDualKeyboard-Linux.tar.gz" -C "$BUILD_ROOT" "$STAGE_NAME"
echo "Built Linux tarball: $OUT_DIR/TeluguDualKeyboard-Linux.tar.gz"

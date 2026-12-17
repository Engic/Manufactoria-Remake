#!/usr/bin/env bash
# Build the macOS .app and a DMG on a macOS host.
# Usage: bash packaging/build_macos.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "build_macos.sh must run on macOS" >&2
  exit 1
fi

ARCH="$(uname -m)"
if [[ "$ARCH" == "x86_64" ]]; then
  ARCH_LABEL="x64"
elif [[ "$ARCH" == "arm64" ]]; then
  ARCH_LABEL="arm64"
else
  ARCH_LABEL="$ARCH"
fi

python -m pip install --quiet pygame pyinstaller pillow
python packaging/make_icns.py
python -m PyInstaller --noconfirm --clean packaging/Manufactoria-macos.spec

test -d "dist/Manufactoria.app"

STAGE="$ROOT/build/dmg-staging"
rm -rf "$STAGE"
mkdir -p "$STAGE"
# Use ditto (not cp -R): cp breaks symlinks inside Python.framework, which
# invalidates the app bundle and makes macOS report it as damaged.
ditto "dist/Manufactoria.app" "$STAGE/Manufactoria.app"

codesign --force --deep --sign - "$STAGE/Manufactoria.app"
codesign --verify --deep --strict --verbose=2 "$STAGE/Manufactoria.app"

# Smoke-test the exact staging app that goes into the DMG. Keep the save file
# outside the signed bundle, otherwise codesign sees an added sealed resource.
SMOKE_DIR="$ROOT/build/smoke-save"
rm -rf "$SMOKE_DIR"
mkdir -p "$SMOKE_DIR"
MANUFACTORIA_SAVE_PATH="$SMOKE_DIR/staging-save.json" \
  SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  "$STAGE/Manufactoria.app/Contents/MacOS/Manufactoria" --shot "$PWD/build/packaged-smoke.png"
test -s "build/packaged-smoke.png"
codesign --verify --deep --strict --verbose=2 "$STAGE/Manufactoria.app"

ln -s /Applications "$STAGE/Applications"

DMG="dist/Manufactoria-${ARCH_LABEL}.dmg"
rm -f "$DMG"
hdiutil create -volname "Manufactoria" -srcfolder "$STAGE" -ov -format UDZO "$DMG"

# Verify the app as users see it after mounting the finished DMG.
MOUNT="$ROOT/build/dmg-mount"
rm -rf "$MOUNT"
mkdir -p "$MOUNT"
cleanup() {
  hdiutil detach "$MOUNT" -quiet >/dev/null 2>&1 || true
  rm -rf "$MOUNT"
}
trap cleanup EXIT
hdiutil attach "$DMG" -nobrowse -readonly -mountpoint "$MOUNT"
test -d "$MOUNT/Manufactoria.app"
codesign --verify --deep --strict --verbose=2 "$MOUNT/Manufactoria.app"
MANUFACTORIA_SAVE_PATH="$SMOKE_DIR/mounted-save.json" \
  SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  "$MOUNT/Manufactoria.app/Contents/MacOS/Manufactoria" --shot "$PWD/build/mounted-smoke.png"
test -s "build/mounted-smoke.png"
codesign --verify --deep --strict --verbose=2 "$MOUNT/Manufactoria.app"
ls -lh "$DMG"
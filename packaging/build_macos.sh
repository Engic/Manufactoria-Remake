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
codesign --force --deep --sign - "dist/Manufactoria.app"
codesign --verify --deep --strict --verbose=2 "dist/Manufactoria.app"

# Smoke-test the packaged binary with dummy SDL drivers.
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  "dist/Manufactoria.app/Contents/MacOS/Manufactoria" --shot "$PWD/build/packaged-smoke.png"
test -s "build/packaged-smoke.png"

STAGE="$ROOT/build/dmg-staging"
rm -rf "$STAGE"
mkdir -p "$STAGE"
cp -R "dist/Manufactoria.app" "$STAGE/"
ln -s /Applications "$STAGE/Applications"

DMG="dist/Manufactoria-${ARCH_LABEL}.dmg"
rm -f "$DMG"
hdiutil create -volname "Manufactoria" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
ls -lh "$DMG"
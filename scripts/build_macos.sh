#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ -x ".venv/bin/pyinstaller" ]]; then
  PYINSTALLER=".venv/bin/pyinstaller"
else
  PYINSTALLER="pyinstaller"
fi

echo "==> Building YT Downloader.app with PyInstaller..."
"$PYINSTALLER" --noconfirm --clean scripts/yt_downloader.spec

APP_PATH="dist/YT Downloader.app"
DMG_PATH="dist/YT-Downloader-macOS.dmg"

if [[ -d "$APP_PATH" && "${SKIP_DMG:-0}" != "1" ]]; then
  echo "==> Creating macOS DMG image..."
  rm -f "$DMG_PATH"
  STAGING_DIR="$(mktemp -d)"
  cp -R "$APP_PATH" "$STAGING_DIR/"
  ln -s /Applications "$STAGING_DIR/Applications"
  hdiutil create -volname "YT Downloader" -srcfolder "$STAGING_DIR" -ov -format UDZO "$DMG_PATH"
  rm -rf "$STAGING_DIR"
  echo "==> Built: $DMG_PATH"
else
  echo "==> Built: $APP_PATH"
fi

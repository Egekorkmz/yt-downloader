# -*- mode: python ; coding: utf-8 -*-
"""Cross-platform PyInstaller spec for YT Downloader (macOS .app & Windows .exe)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).resolve().parent
SRC = ROOT / "src"
ASSETS = ROOT / "assets"
APP_NAME = "YT Downloader"

ICON_ICO = ASSETS / "icon.ico"
ICON_ICNS = ASSETS / "icon.icns"
WIN_ICON = str(ICON_ICO) if (sys.platform == "win32" and ICON_ICO.is_file()) else None
MAC_ICON = str(ICON_ICNS) if (sys.platform == "darwin" and ICON_ICNS.is_file()) else None

hiddenimports = [
    *collect_submodules("yt_dlp"),
    "imageio_ffmpeg",
]

binaries = []
try:
    import imageio_ffmpeg

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    if ffmpeg_exe and os.path.isfile(ffmpeg_exe):
        target_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
        binaries.append((ffmpeg_exe, "."))
        # Also ensure a predictable filename when bundled inside sys._MEIPASS
        if os.path.basename(ffmpeg_exe) != target_name:
            staged_dir = ROOT / "build" / "ffmpeg_staged"
            staged_dir.mkdir(parents=True, exist_ok=True)
            staged_exe = staged_dir / target_name
            if not staged_exe.exists():
                import shutil

                shutil.copy2(ffmpeg_exe, staged_exe)
            binaries = [(str(staged_exe), ".")]
except Exception:
    pass

a = Analysis(
    [str(SRC / "yt_downloader" / "__main__.py")],
    pathex=[str(SRC)],
    binaries=binaries,
    datas=[],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "unittest"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=WIN_ICON,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name=APP_NAME,
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name=f"{APP_NAME}.app",
        icon=MAC_ICON,
        bundle_identifier="com.ytdownloader.app",
        info_plist={
            "CFBundleShortVersionString": "0.1.0",
            "NSHighResolutionCapable": True,
        },
    )

"""FFmpeg discovery and cross-platform file manager utilities."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def _bundled_ffmpeg_path() -> Path | None:
    meipass = getattr(sys, "_MEIPASS", None)
    if not meipass:
        return None
    exe_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    candidate = Path(meipass) / exe_name
    return candidate if candidate.is_file() else None


def find_ffmpeg(custom_path: str | None = None) -> str | None:
    """Locate an FFmpeg executable.

    Lookup order:
    1. Explicit custom path (if provided and exists).
    2. PyInstaller bundled binary inside ``sys._MEIPASS``.
    3. System ``PATH`` via ``shutil.which("ffmpeg")``.
    4. ``imageio_ffmpeg.get_ffmpeg_exe()`` fallback.
    """
    if custom_path:
        custom = Path(custom_path).expanduser()
        if custom.is_file():
            return str(custom)

    bundled = _bundled_ffmpeg_path()
    if bundled is not None:
        return str(bundled)

    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg

    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).is_file():
            return exe
    except Exception:
        pass

    return None


def open_path_in_file_manager(path: str, reveal: bool = True) -> bool:
    """Open a file or reveal it inside the OS file manager."""
    target = Path(path).expanduser()
    if not target.exists():
        return False

    try:
        if sys.platform == "darwin":
            cmd = ["open", "-R", str(target)] if (reveal and target.is_file()) else ["open", str(target)]
            subprocess.Popen(cmd)
        elif sys.platform == "win32":
            if reveal and target.is_file():
                subprocess.Popen(["explorer", f"/select,{target}"])
            else:
                os.startfile(str(target))  # type: ignore[attr-defined]
        else:
            open_target = target.parent if (reveal and target.is_file()) else target
            subprocess.Popen(["xdg-open", str(open_target)])
        return True
    except Exception:
        return False

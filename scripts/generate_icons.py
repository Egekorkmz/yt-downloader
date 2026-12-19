"""Generate cross-platform app icon assets (PNG, ICNS, ICO) for YT Downloader."""

from __future__ import annotations

import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QGuiApplication

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
ASSETS = ROOT / "assets"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from yt_downloader.ui.widgets.primitives import make_app_icon_pixmap  # noqa: E402


def _pixmap_to_png_bytes(size: int) -> bytes:
    pixmap = make_app_icon_pixmap(size, with_padding=True)
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    pixmap.save(buf, "PNG")
    data = bytes(buf.data())
    buf.close()
    return data


def _write_ico(out_path: Path, sizes: list[int]) -> None:
    """Write a standard Windows multi-resolution PNG-in-ICO file."""
    images = [(sz, _pixmap_to_png_bytes(sz)) for sz in sizes]
    header = struct.pack("<HHH", 0, 1, len(images))
    entries = bytearray()
    payload = bytearray()
    offset = 6 + 16 * len(images)

    for sz, png_bytes in images:
        dim = 0 if sz >= 256 else sz
        entries.extend(
            struct.pack(
                "<BBBBHHII",
                dim,
                dim,
                0,
                0,
                1,
                32,
                len(png_bytes),
                offset,
            )
        )
        payload.extend(png_bytes)
        offset += len(png_bytes)

    out_path.write_bytes(header + bytes(entries) + bytes(payload))


def _write_icns(out_path: Path) -> None:
    """Build macOS .icns using iconutil from a temporary .iconset."""
    iconutil = shutil.which("iconutil")
    if not iconutil:
        raise RuntimeError("iconutil not found (required on macOS to generate .icns)")

    spec = [
        (16, "icon_16x16.png"),
        (32, "icon_16x16@2x.png"),
        (32, "icon_32x32.png"),
        (64, "icon_32x32@2x.png"),
        (128, "icon_128x128.png"),
        (256, "icon_128x128@2x.png"),
        (256, "icon_256x256.png"),
        (512, "icon_256x256@2x.png"),
        (512, "icon_512x512.png"),
        (1024, "icon_512x512@2x.png"),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "AppIcon.iconset"
        iconset.mkdir()
        for sz, name in spec:
            (iconset / name).write_bytes(_pixmap_to_png_bytes(sz))
        subprocess.run(
            [iconutil, "-c", "icns", str(iconset), "-o", str(out_path)],
            check=True,
        )


def main() -> int:
    QGuiApplication.instance() or QGuiApplication([])
    ASSETS.mkdir(parents=True, exist_ok=True)

    png_path = ASSETS / "icon.png"
    png_path.write_bytes(_pixmap_to_png_bytes(1024))
    print(f"Wrote {png_path}")

    ico_path = ASSETS / "icon.ico"
    _write_ico(ico_path, [16, 24, 32, 48, 64, 128, 256])
    print(f"Wrote {ico_path}")

    if sys.platform == "darwin":
        icns_path = ASSETS / "icon.icns"
        _write_icns(icns_path)
        print(f"Wrote {icns_path}")
    else:
        print("Skipping .icns generation (macOS only)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
